#!/usr/bin/env python3
"""생성된 페이지 자체 점검.

python3 tools/verify.py
  * 모든 HTML의 UTF-8/구조/필수 요소 확인
  * JSON-LD 파싱·페이지 성격에 맞는 스키마(Product/Offer 금지) 확인
  * 상대 링크(/ 포함)가 실제 파일을 가리키는지, 홈 링크가 '/'인지 확인
  * GA4 ID 유지·'/index.html' → '/' 경로 정규화 확인
  * 표·직답·메타 길이 확인
"""

from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "param", "source", "track", "wbr"}

# 방송집템은 상품을 직접 파는 쇼핑몰이 아니라 방송템을 정리·비교하는 정보 사이트다.
# 제품 스니펫·판매자 목록을 부르는 Product/Offer 계열과 실제로 없는 리뷰·평점을 쓰지 않는다.
BANNED_LD = {"Product", "Offer", "AggregateOffer", "AggregateRating", "Review"}


def ld_types_of(obj) -> set[str]:
    """JSON-LD 안에 쓰인 @type을 모두 모은다(중첩 포함)."""
    found: set[str] = set()
    if isinstance(obj, dict):
        kind = obj.get("@type")
        if isinstance(kind, str):
            found.add(kind)
        elif isinstance(kind, list):
            found.update(k for k in kind if isinstance(k, str))
        for value in obj.values():
            found |= ld_types_of(value)
    elif isinstance(obj, list):
        for value in obj:
            found |= ld_types_of(value)
    return found


def expected_ld_types(rel: Path) -> tuple[str, ...]:
    """페이지 종류별로 반드시 있어야 하는 JSON-LD 타입."""
    if rel.parts[0] == "items":
        return ("Article", "BreadcrumbList", "FAQPage")
    if rel.parts[0] == "guides":
        return ("CollectionPage", "BreadcrumbList", "FAQPage")
    if str(rel) == "index.html":
        return ("WebSite", "ItemList")
    return ()


class Checker(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.errors: list[str] = []
        self.text: list[str] = []
        self.hrefs: list[str] = []
        self.imgs: list[str] = []
        self.ldjson: list[str] = []
        self.tables = 0
        self.h2 = 0
        self.in_script = False
        self.in_style = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table":
            self.tables += 1
        if tag == "h2":
            self.h2 += 1
        if tag == "a" and a.get("href"):
            self.hrefs.append(a["href"])
        if tag == "img" and a.get("src"):
            self.imgs.append(a["src"])
            if not a.get("alt"):
                self.errors.append(f"alt 없는 이미지: {a['src']}")
        if tag == "script":
            self.in_script = True
            if a.get("type") == "application/ld+json":
                self._ld_start = True
        if tag == "style":
            self.in_style = True
        if tag not in VOID:
            self.stack.append(tag)

    handle_startendtag = lambda self, tag, attrs: None  # noqa: E731

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if tag == "script__":
            pass
        if tag == "script":
            self.in_script = False
        if tag == "style":
            self.in_style = False
        if not self.stack:
            self.errors.append(f"닫는 태그 과다: </{tag}>")
            return
        if self.stack[-1] != tag:
            self.errors.append(f"태그 중첩 오류: <{self.stack[-1]}> 안에서 </{tag}>")
            # 복구: 가장 가까운 일치까지 pop
            if tag in self.stack:
                while self.stack and self.stack.pop() != tag:
                    pass
            return
        self.stack.pop()

    def handle_data(self, data):
        if self.in_script:
            if getattr(self, "_ld_start", False):
                self.ldjson.append(data)
            return
        if not self.in_style:
            self.text.append(data)

    def close(self):
        super().close()
        if self.stack:
            self.errors.append("닫히지 않은 태그: " + ", ".join(self.stack))


def check_file(path: Path) -> list[str]:
    problems: list[str] = []
    raw = path.read_text(encoding="utf-8")
    c = Checker()
    c._ld_start = False
    c.feed(raw)
    c.close()
    rel = path.relative_to(ROOT)

    problems += [f"{rel}: {err}" for err in c.errors]

    if 'lang="ko"' not in raw:
        problems.append(f"{rel}: lang=ko 없음")
    if "<title>" not in raw:
        problems.append(f"{rel}: title 없음")
    if 'name="description"' not in raw:
        problems.append(f"{rel}: description 없음")
    if 'rel="canonical"' not in raw:
        problems.append(f"{rel}: canonical 없음")
    if "og:title" not in raw:
        problems.append(f"{rel}: og:title 없음")

    # JSON-LD
    ld_types: set[str] = set()
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S):
        try:
            obj = json.loads(block)
            if "@context" not in obj:
                problems.append(f"{rel}: JSON-LD @context 없음")
            ld_types |= ld_types_of(obj)
        except json.JSONDecodeError as exc:
            problems.append(f"{rel}: JSON-LD 파싱 실패 {exc}")

    banned_ld = ld_types & BANNED_LD
    if banned_ld:
        problems.append(f"{rel}: Product/Offer 계열 JSON-LD 남음 ({', '.join(sorted(banned_ld))})")
    for need in expected_ld_types(Path(rel)):
        if need not in ld_types:
            problems.append(f"{rel}: JSON-LD {need} 없음")

    # 홈 링크는 '/' 하나. '/index.html'·'../index.html'이 다시 생기면 GA4에 경로가 둘로 쌓인다.
    for href in c.hrefs:
        if "index.html" in href:
            problems.append(f"{rel}: 홈 링크가 /가 아님 ({href})")
    if 'href="/"' not in raw:
        problems.append(f"{rel}: 홈 링크(/) 없음")

    # GA4 — ID 유지 + '/index.html' 접속을 '/'로 정규화해 보내는지
    if "G-00SNQX49ZQ" not in raw:
        problems.append(f"{rel}: GA4 태그(G-00SNQX49ZQ) 없음")
    else:
        if "page_path" not in raw or "page_location" not in raw:
            problems.append(f"{rel}: GA4 page_path/page_location 정규화 없음")
        if "\\/index\\.html$" not in raw:
            problems.append(f"{rel}: GA4 '/index.html' → '/' 정규식 없음")

    # 상대·루트 기준 링크
    for href in c.hrefs:
        if href.startswith(("http://", "https://", "mailto:", "#", "data:")):
            continue
        target = href.split("#")[0].split("?")[0]
        if not target:
            continue
        if target.startswith("/"):
            base = ROOT / target.lstrip("/")
        else:
            base = (path.parent / target).resolve()
        if target.endswith("/") or base.is_dir():
            if not (base / "index.html").exists():
                problems.append(f"{rel}: 깨진 링크 {href}")
        elif not base.exists():
            problems.append(f"{rel}: 깨진 링크 {href}")

    # 이미지 파일 존재 확인
    for src in c.imgs:
        if src.startswith(("http://", "https://", "data:")):
            continue
        target = src.split("?")[0]
        if not (path.parent / target).resolve().exists():
            problems.append(f"{rel}: 깨진 이미지 {src}")

    # 표 / 직답 / 본문 분량
    text = " ".join(" ".join(c.text).split())
    if c.tables == 0 and path.name not in {"about.html", "privacy.html", "contact.html"}:
        problems.append(f"{rel}: <table> 없음")
    if c.h2 < 2 and path.name not in {"about.html", "privacy.html", "contact.html"}:
        problems.append(f"{rel}: h2 부족({c.h2})")
    if len(text) < 900:
        problems.append(f"{rel}: 본문 텍스트 부족({len(text)}자)")
    if "광고 영역" in text:
        problems.append(f"{rel}: 빈 광고 자리(placeholder) 문구 남음")

    # 필수 페이지 4종 세트 — 목자에 ‘이용약관’이 모든 페이지에 있어야 한다
    if 'href="terms.html"' not in raw and 'href="../terms.html"' not in raw:
        problems.append(f"{rel}: 목자 이용약관 링크 없음")

    # 해시 라우팅 금지
    if re.search(r'href="#/', raw):
        problems.append(f"{rel}: 해시 라우팅 발견")
    return problems


def main() -> int:
    files = (sorted(ROOT.glob("*.html"))
             + sorted((ROOT / "items").glob("*.html"))
             + sorted((ROOT / "guides").glob("*.html")))
    all_problems: list[str] = []
    for f in files:
        all_problems += check_file(f)

    # 메타 길이 — 아이템
    for f in (ROOT / "items").glob("*.html"):
        raw = f.read_text(encoding="utf-8")
        title = re.search(r"<title>(.*?)</title>", raw, re.S).group(1)
        desc = re.search(r'name="description" content="(.*?)"', raw, re.S).group(1)
        if len(title) > 40:
            all_problems.append(f"{f.name}: title {len(title)}자")
        if len(desc) > 80:
            all_problems.append(f"{f.name}: description {len(desc)}자")
        og = re.search(r'property="og:image" content="(.*?)"', raw, re.S)
        if not og:
            all_problems.append(f"{f.name}: og:image 없음")
        elif "/assets/items/" not in og.group(1):
            all_problems.append(f"{f.name}: og:image가 제품 사진이 아님 ({og.group(1)})")
        else:
            local = og.group(1).split("/assets/", 1)[1]
            if not (ROOT / "assets" / local).exists():
                all_problems.append(f"{f.name}: og:image 파일 없음 ({local})")

    # 메타 길이 — 모음 페이지
    guide_titles: dict[str, str] = {}
    for f in (ROOT / "guides").glob("*.html"):
        raw = f.read_text(encoding="utf-8")
        title = re.search(r"<title>(.*?)</title>", raw, re.S).group(1)
        desc = re.search(r'name="description" content="(.*?)"', raw, re.S).group(1)
        rel = f"guides/{f.name}"
        if len(title) > 40:
            all_problems.append(f"{rel}: title {len(title)}자")
        if len(desc) > 80:
            all_problems.append(f"{rel}: description {len(desc)}자")
        if title in guide_titles:
            all_problems.append(f"{rel}: title 중복 ({guide_titles[title]}와 같음)")
        guide_titles[title] = rel
        if 'property="og:image"' not in raw:
            all_problems.append(f"{rel}: og:image 없음")
        if 'rel="canonical" href="https://bangsongzip.kr/guides/' not in raw:
            all_problems.append(f"{rel}: canonical이 /guides/ 경로가 아님")

    # 이용약관 — 필수 정적 페이지
    terms = ROOT / "terms.html"
    if not terms.exists():
        all_problems.append("terms.html: 파일 없음")
    else:
        raw = terms.read_text(encoding="utf-8")
        title = re.search(r"<title>(.*?)</title>", raw, re.S).group(1)
        desc = re.search(r'name="description" content="(.*?)"', raw, re.S).group(1)
        if len(title) > 40:
            all_problems.append(f"terms.html: title {len(title)}자")
        if len(desc) > 80:
            all_problems.append(f"terms.html: description {len(desc)}자")
        if 'rel="canonical" href="https://bangsongzip.kr/terms.html"' not in raw:
            all_problems.append("terms.html: canonical이 /terms.html이 아님")
        if "G-00SNQX49ZQ" not in raw:
            all_problems.append("terms.html: GA4 태그 없음")
        if "이용약관" not in raw:
            all_problems.append("terms.html: 본문 제목 없음")

    # 사이트맵 — 모든 URL이 실제 파일을 가리키는지, 약관 URL 포함 여부
    sitemap = ROOT / "sitemap.xml"
    if not sitemap.exists():
        all_problems.append("sitemap.xml: 파일 없음")
    else:
        locs = re.findall(r"<loc>(.*?)</loc>", sitemap.read_text(encoding="utf-8"))
        if "https://bangsongzip.kr/terms.html" not in locs:
            all_problems.append("sitemap.xml: terms.html 없음")
        for loc in locs:
            path = loc.replace("https://bangsongzip.kr", "")
            if path in ("", "/"):
                target = ROOT / "index.html"
            elif path.endswith("/"):
                target = ROOT / path.strip("/") / "index.html"
            else:
                target = ROOT / path.lstrip("/")
            if not target.exists():
                all_problems.append(f"sitemap.xml: 파일 없는 URL {loc}")

    for f in files:
        print(f"  ✓ {f.relative_to(ROOT)} ({f.stat().st_size:,} bytes)")

    # ---- 2026-12 개편 점검 -------------------------------------------------
    data = json.loads((ROOT / "data" / "items.json").read_text(encoding="utf-8"))
    n_items = len(data["items"])
    slugs = [it["slug"] for it in data["items"]]

    # 1) 홈 목록과 데이터 동기화 (17개 전부 노출)
    index_raw = (ROOT / "index.html").read_text(encoding="utf-8")
    cards = len(re.findall(r'<article class="card"', index_raw))
    if cards != n_items:
        all_problems.append(f"index.html: 홈 카드 {cards}개 ≠ 데이터 {n_items}개")
    for slug in slugs:
        if f'href="items/{slug}.html"' not in index_raw:
            all_problems.append(f"index.html: '{slug}' 카드 링크 없음")

    # 2) 애드센스 placeholder·부풀린 정가 문구 잔존 여부
    for f in files:
        raw = f.read_text(encoding="utf-8")
        for banned in ("광고 영역 (Google AdSense)", "정가 399,000원", "72% 할인", "지금 많이 보는"):
            if banned in raw:
                all_problems.append(f"{f.relative_to(ROOT)}: 금지 문구 '{banned}' 발견")

    # 3) 상세 상단 3줄 요약·접힘 목차·모바일 하단 바·GA4 이벤트
    for f in (ROOT / "items").glob("*.html"):
        raw = f.read_text(encoding="utf-8")
        if 'class="vs-summary"' not in raw or raw.count('class="vs-k"') != 3:
            all_problems.append(f"{f.name}: 원본 vs 대체 3줄 요약 누락")
        if '<details class="toc" data-toc>' not in raw or 'class="toc-count"' not in raw:
            all_problems.append(f"{f.name}: 접힘 목차(details) 누락")
        if 'class="sticky-cta"' not in raw or "sticky-cta-main" not in raw:
            all_problems.append(f"{f.name}: 모바일 하단 구매 바 누락")
        if 'class="end-cta"' not in raw:
            all_problems.append(f"{f.name}: 본문 끝 CTA 누락")
        if "data-ga-event=\"click_original_product\"" not in raw and \
           "data-ga-event=\"click_alternative_product\"" not in raw:
            all_problems.append(f"{f.name}: GA4 클릭 이벤트 속성 없음")

    # 4) 카드 대체템 가격 칩 (대체템이 확인된 아이템 수만큼)
    alt_count = sum(1 for it in data["items"] if (it.get("alternative") or {}).get("url"))
    if index_raw.count('class="card-alt"') < alt_count:
        all_problems.append("index.html: 대체템 가격 칩이 대체템 보유 아이템 수보다 적음")

    # 5) 홈 상단 검색창
    if 'class="hero-search"' not in index_raw or 'id="q"' not in index_raw:
        all_problems.append("index.html: 홈 상단 검색창 누락")

    # 6) RSS — RSS 2.0, 아이템 + 가이드 포함, 로컬 링크 파일 존재
    rss = ROOT / "rss.xml"
    if not rss.exists():
        all_problems.append("rss.xml: 파일 없음")
    else:
        raw = rss.read_text(encoding="utf-8")
        if "<rss version=\"2.0\"" not in raw:
            all_problems.append("rss.xml: RSS 2.0 선언 없음")
        items_in_rss = raw.count("<item>")
        if items_in_rss != n_items + 5:
            all_problems.append(f"rss.xml: 항목 {items_in_rss}개 (아이템 {n_items} + 가이드 5 = {n_items + 5} 기대)")
        if "/guides/value-alternatives.html" not in raw:
            all_problems.append("rss.xml: 가이드 항목 없음")
        for loc in re.findall(r"<link>(.*?)</link>", raw):
            path = loc.replace("https://bangsongzip.kr", "")
            if path in ("", "/"):
                target = ROOT / "index.html"
            elif path.endswith("/"):
                target = ROOT / path.strip("/") / "index.html"
            else:
                target = ROOT / path.lstrip("/")
            if not target.exists():
                all_problems.append(f"rss.xml: 파일 없는 링크 {loc}")

    # 7) GA4 이벤트 이름이 JS와 HTML에서 같게 쓰이는지
    cta_js = (ROOT / "assets" / "cta.js").read_text(encoding="utf-8")
    if "click_original_product" not in cta_js or "click_alternative_product" not in cta_js:
        all_problems.append("assets/cta.js: GA4 이벤트 이름(click_original_product/click_alternative_product) 없음")

    # 8) 운영 설정 보존 (CNAME·GA4·IndexNow)
    cname = (ROOT / "CNAME").read_text(encoding="utf-8").strip() if (ROOT / "CNAME").exists() else ""
    if cname != "bangsongzip.kr":
        all_problems.append(f"CNAME: '{cname}' (bangsongzip.kr 기대)")
    if "G-00SNQX49ZQ" not in index_raw:
        all_problems.append("index.html: GA4 ID 누락")
    key_files = [p for p in ROOT.glob("*.txt") if re.fullmatch(r"[0-9a-f]{32}", p.stem)]
    if not key_files:
        all_problems.append("IndexNow 키 파일(*.txt) 없음")

    if all_problems:
        print("\n문제 발견:")
        for p in all_problems:
            print("  ✗", p)
        return 1
    print(f"\n점검 통과 · HTML {len(files)}개")
    return 0


if __name__ == "__main__":
    sys.exit(main())
