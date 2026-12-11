#!/usr/bin/env python3
"""생성된 페이지 자체 점검.

python3 tools/verify.py
  * 모든 HTML의 UTF-8/구조/필수 요소 확인
  * JSON-LD 파싱
  * 상대 링크가 실제 파일을 가리키는지 확인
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
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S):
        try:
            obj = json.loads(block)
            if "@context" not in obj:
                problems.append(f"{rel}: JSON-LD @context 없음")
        except json.JSONDecodeError as exc:
            problems.append(f"{rel}: JSON-LD 파싱 실패 {exc}")

    # 상대 링크
    for href in c.hrefs:
        if href.startswith(("http://", "https://", "mailto:", "#", "data:")):
            continue
        target = href.split("#")[0].split("?")[0]
        if not target:
            continue
        if not (path.parent / target).resolve().exists():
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
    if "광고 영역" in text and "AdSense" not in raw:
        problems.append(f"{rel}: 광고 표기 확인 필요")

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

    if all_problems:
        print("\n문제 발견:")
        for p in all_problems:
            print("  ✗", p)
        return 1
    print(f"\n점검 통과 · HTML {len(files)}개")
    return 0


if __name__ == "__main__":
    sys.exit(main())
