#!/usr/bin/env python3
"""방송집템 (bangsongzip.kr) 정적 사이트 생성기.

data/items.json 하나만 고치고 `python3 build.py`를 실행하면
index.html, items/*.html, about/privacy/terms/contact, sitemap.xml, rss.xml,
robots.txt, assets/og-cover.png 가 다시 만들어집니다.

설계 원칙(SEO/GEO):
  * 모든 텍스트·제목·표·링크가 완성된 HTML에 그대로 들어간다(CSR 없음).
  * 표는 항상 실제 <table> 요소이고, 표 앞에 표를 설명하는 문장이 있다.
  * 질문형 h2/h3 아래에 한 문장 직답을 둔다.
  * 페이지마다 고유 canonical, description, OG, JSON-LD를 넣는다.
"""

from __future__ import annotations

import html
import json
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote, urlsplit

ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data" / "items.json"
ASSETS = ROOT / "assets"
IMAGES_DIR = ASSETS / "items"
ITEMS_DIR = ROOT / "items"

# 제품 사진: 브랜드 공식몰·공식 판매처가 공개한 제품 이미지만 assets/items/에 둔다.
IMAGE_EXTS = ("jpg", "jpeg", "png", "webp", "svg")

# 사진이 제품 누끼(흰 배경)가 아니라 생활 장면이면 카드에서 채워 보여 준다.
COVER_FIT = {
    "truecook-square-pan-set", "nothyang-bangjja-jeongol", "juko-egg-cooker",
    "ninja-crispi-airfryer", "fiego-hipseat",
}

# 생활 장면 사진에서 제품이 화면 아래쪽에 있는 경우 크롭 기준점을 내린다.
FOCAL = {
    "fiego-hipseat": "bottom",
}

# 사진 출처(제품 페이지 하단 캡션에 표기)
IMAGE_CREDIT = {
    "vitalplant-rollpan": "바이탈플랜트 공식 판매처 상품 이미지",
    "altenbach-xcucine-4l": "알텐바흐 공식몰 제품 이미지",
    "kapka-mindpop-pan": "캅카(KAPKA) 공식 제품 이미지",
    "kovea-xon-burner": "코베아 엑스온 제품 이미지",
    "truecook-square-pan-set": "트루쿡 공식 판매처 상품 이미지",
    "nothyang-bangjja-jeongol": "놋향 공식몰 제품 이미지",
    "juko-egg-cooker": "주코(ZUCO) 공식 판매처 제품 이미지",
    "daiso-cateye-sunglasses": "다이소몰 제품 이미지",
    "cuckoo-lowcarb-rice-cooker": "쿠쿠 공식 판매처 제품 이미지",
    "ninja-crispi-airfryer": "닌자 크리스피 공식 판매처 제품 이미지",
    "claymore-selene-lamp": "크레모아 공식 판매처(프리즘) 제품 이미지",
    "fiego-hipseat": "피에고 공식몰 제품 이미지",
    "scrubdaddy-mommy": "스크럽대디 공식 브랜드 스토어 제품 이미지",
    "lavikit-soktubl-capsule": "라비킷 공식 제품 이미지",
    "lecreuset-rectangular-plate": "르크루제 공식몰 제품 이미지",
    "comet-yangen-pot": "코멧 상품 이미지",
    "joart-half-tree": "조아트 공식 판매처(쿠팡) 제품 이미지",
    "retro-phone-handset": "UB(유비코퍼레이션) 공식 판매처(쿠팡) 제품 이미지",
}

KST = timezone(timedelta(hours=9))
BUILD_STAMP = datetime.now(KST).strftime("%Y-%m-%d")

e = html.escape

# --------------------------------------------------------------------------
# 공통 삽입 코드
# --------------------------------------------------------------------------
# Google Analytics 4 — 모든 페이지 <head>에 들어간다. 외부 스크립트는 gtag.js 하나뿐이다.
# 홈 경로 정규화: '/index.html'(그리고 '/guides/index.html' 같은 하위 index)로 들어와도
# GA4에는 디렉터리 주소('/' 또는 '/guides/') 하나로만 집계되게 한다.
#  1) gtag보다 먼저 history.replaceState로 주소의 경로를 바꿔, GA4가 스스로 보내는
#     기본 page_view가 정규화된 주소를 쓰게 하고,
#  2) config에도 정규화한 page_path·page_location을 넘겨 이후 이벤트도 같은 경로로 묶는다.
#  (config의 page_location만으로는 기본 page_view가 바뀌지 않는 것을 확인해 위 1)을 함께 넣었다)
GA4_SNIPPET = """<script async src="https://www.googletagmanager.com/gtag/js?id=G-00SNQX49ZQ"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){dataLayer.push(arguments);}
  gtag('js', new Date());
  (function () {
    var url = new URL(window.location.href);
    var path = url.pathname.replace(/\\/index\\.html$/, "/");
    try {
      if (path !== url.pathname) {
        window.history.replaceState(null, "", path + url.search + url.hash);
      }
    } catch (err) { /* 파일로 열었을 때 등 history를 못 쓰는 환경은 무시 */ }
    var cfg = {page_path: path + url.search};
    if (url.origin && url.origin !== "null") cfg.page_location = url.origin + path + url.search;
    gtag('config', 'G-00SNQX49ZQ', cfg);
  })();
</script>"""

# 공유 바 — 아이템 상세·가이드 하단에 들어간다. 동작은 assets/share.js 하나로 처리한다.
SHARE_BAR = """<div class="share-bar" data-share>
      <span class="share-label">이 글 공유하기</span>
      <button type="button" class="share-btn" data-share-copy>링크 복사</button>
      <button type="button" class="share-btn" data-share-native>공유하기</button>
      <p class="share-feedback" role="status" aria-live="polite" hidden></p>
    </div>"""

# 쿠팡 파트너스 대가성 고지 — 심사 기준(게시물 최상단·본문과 구별되는 큰 글자·눈에 띄는 색·
# 조건부 표현 없는 명확한 문구)에 맞춰 아이템·가이드·홈의 첫 부분에 같은 배너를 둔다.
PARTNER_DISCLOSURE_TEXT = "이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."


def disclosure_top_html() -> str:
    return ('<aside class="disclosure disclosure-top" role="note">'
            '<strong>제휴 고지</strong>'
            f'<p>{e(PARTNER_DISCLOSURE_TEXT)}</p></aside>')


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def load_data() -> dict:
    with DATA_PATH.open(encoding="utf-8") as fp:
        return json.load(fp)


def won(value: int) -> str:
    return f"{value:,}원"


def item_image(slug: str) -> dict | None:
    """assets/items/{slug}.{ext} 제품 사진을 찾아 상대 경로·크기와 함께 돌려준다."""
    for ext in IMAGE_EXTS:
        path = IMAGES_DIR / f"{slug}.{ext}"
        if not path.exists():
            continue
        width = height = None
        if ext != "svg":
            try:
                from PIL import Image
                with Image.open(path) as im:
                    width, height = im.size
            except Exception:
                pass
        return {
            "rel": f"assets/items/{slug}.{ext}",
            "width": width,
            "height": height,
            "fit": "cover" if slug in COVER_FIT else "contain",
            "focal": FOCAL.get(slug, "center"),
            "credit": IMAGE_CREDIT.get(slug, "브랜드·공식 판매처 제품 이미지"),
        }
    return None


def img_attrs(image: dict, *, cls: str = "", prefix: str = "", priority: bool = False) -> str:
    """<img> 공통 속성. 크기를 알면 width/height로 레이아웃 흔들림을 막는다.

    priority=True 는 상세 페이지 대표 이미지처럼 첫 화면에 바로 보이는 이미지에 쓴다.
    모바일 LCP를 위해 즉시 로드하고, 목록 카드 이미지는 기본값(lazy)을 유지한다.
    """
    parts = [f'src="{e(prefix + image["rel"])}"']
    if image.get("width") and image.get("height"):
        parts += [f'width="{image["width"]}"', f'height="{image["height"]}"']
    if priority:
        parts += ['loading="eager"', 'fetchpriority="high"', 'decoding="async"']
    else:
        parts += ['loading="lazy"', 'decoding="async"']
    if cls:
        parts.insert(0, f'class="{cls}"')
    return " ".join(parts)


def rel(path: str, prefix: str = "") -> str:
    """사이트 루트 기준 경로를 현재 페이지 깊이에 맞춰 상대 경로로 바꾼다.

    '/'로 시작하는 경로는 루트 기준 절대 경로로 그대로 둔다(홈 링크 '/' 통일용).
    """
    if path.startswith(("http://", "https://", "mailto:", "#")):
        return path
    if path.startswith("/"):
        return path
    return prefix + path.lstrip("/")


def jsonld_script(obj: dict | list) -> str:
    payload = json.dumps(obj, ensure_ascii=False, indent=None, separators=(",", ":"))
    return f'<script type="application/ld+json">{payload}</script>'


def table_html(table: dict) -> str:
    head = "".join(f'<th scope="col">{e(h)}</th>' for h in table["head"])
    body_rows = []
    for row in table["rows"]:
        cells = []
        for i, cell in enumerate(row):
            tag = "th" if i == 0 else "td"
            scope = ' scope="row"' if i == 0 else ""
            cells.append(f"<{tag}{scope}>{e(cell)}</{tag}>")
        body_rows.append("<tr>" + "".join(cells) + "</tr>")
    return f"""
    <figure class="data-figure">
      <figcaption>{e(table["caption"])}</figcaption>
      <div class="table-wrap">
        <table>
          <thead><tr>{head}</tr></thead>
          <tbody>{''.join(body_rows)}</tbody>
        </table>
      </div>
    </figure>"""


def is_comparison_table(item: dict, table: dict) -> bool:
    """이 표가 대체템 비교표인지 — 머리글에 대체템 이름이 있는지로 판단한다."""
    alt = item.get("alternative") or {}
    return bool(alt.get("name")) and alt["name"] in table.get("head", [])


def is_sold_out(item: dict) -> bool:
    """품절 여부 — 데이터의 availability와 가격 표기('품절')를 함께 본다."""
    if item.get("availability") == "SoldOut":
        return True
    return "품절" in f'{item.get("price", "")} {item.get("price_note", "")}'


def savings_of(item: dict) -> int | None:
    """원본과 대체템의 차액. 대체템이 없거나 더 비싸면 None(억지 절약액을 만들지 않는다)."""
    alt_price = alt_price_value(item)
    if alt_price is None:
        return None
    diff = item["price_value"] - alt_price
    return diff if diff > 0 else None


def original_cta_label(item: dict) -> str:
    """원상품 버튼 문구 — 가격과 행동을 함께 적는다.

    표시 가격이 쿠팡이 아닌 다른 판매처(컬리 등)에서 확인한 값이면
    items.json의 price_source로 그 사실을 밝히고 '쿠팡 현재가'라고 쓰지 않는다.
    """
    if is_sold_out(item):
        return f"원본 정보 · 품절 ({item['price']})"
    merchant = item.get("price_source") or (
        "쿠팡" if is_coupang_link(item["links"][0]["url"]) else "판매처")
    return f"{merchant} 현재가 확인 · {item['price']}"


def alternative_cta_label(item: dict) -> str:
    """대체템 버튼 문구 — 절약액이 확인되면 절약액, 아니면 실제 가격을 적는다."""
    alt = item.get("alternative") or {}
    if not alt.get("url"):
        return ""
    alt_price = alt_price_value(item)
    saving = savings_of(item)
    source = item.get("alt_price_source") or ""
    qualifier = f" ({source} 기준)" if source else ""
    if saving and alt_price:
        return f"{savings_phrase(item['price_value'], alt_price)} 아끼는 대체템 보기{qualifier}"
    if alt_price:
        return f"대체템 보기 · {won(alt_price)}{qualifier}"
    return "대체템 보기"


def cta_actions(item: dict, placement: str) -> list[dict]:
    """페이지 CTA 버튼 목록 — 원상품·대체템 순서. 품절과 대체템 유무에 따라 달라진다.

    kind는 GA4 이벤트 이름(click_original_product / click_alternative_product)을 고를 때 쓴다.
    """
    sold_out = is_sold_out(item)
    alt = item.get("alternative") or {}
    primary = item["links"][0]
    actions: list[dict] = []

    # 원상품 — 품절이면 정보 확인용으로만 남기고, 링크가 검색뿐이면 버튼을 만들지 않는다.
    # hero_cta가 있으면 '같은 상품의 다른 판매처' 링크·문구를 대표로 쓴다(가격이 확인된 판매처).
    override = item.get("hero_cta") or {}
    override_url = override.get("url") or ""
    if override_url and (override_url == (alt.get("url") or "") or sold_out):
        override_url = ""
    if not sold_out:
        url = override_url or primary["url"]
        actions.append({
            "kind": "original", "url": url,
            "label": override.get("label") if override_url else original_cta_label(item),
            "rel": "sponsored nofollow noopener" if is_coupang_link(url)
                   else "nofollow noopener",
            "short": f"원상품 · {item['price']}",
            "placement": placement,
        })
    elif primary.get("kind") != "search":
        actions.append({
            "kind": "original", "url": primary["url"],
            "label": original_cta_label(item),
            "rel": "nofollow noopener",
            "short": "원본 정보",
            "placement": placement,
        })

    if alt.get("url"):
        alt_price = alt_price_value(item)
        actions.append({
            "kind": "alternative", "url": alt["url"],
            "label": alternative_cta_label(item),
            "rel": "nofollow sponsored noopener",
            "short": f"대체템 · {won(alt_price)}" if alt_price else "대체템",
            "placement": placement,
        })
    else:
        override = item.get("hero_cta") or {}
        if override.get("url") and override["url"] != primary["url"]:
            actions.append({
                "kind": "alternative", "url": override["url"],
                "label": override.get("label") or "대안 보기",
                "rel": "nofollow sponsored noopener",
                "short": "대안 보기",
                "placement": placement,
            })

    # 품절이면 지금 살 수 있는 쪽이 대표 버튼(primary)이 되지만, 버튼 순서는 원상품·대체템으로 둔다.
    return actions


def primary_kind(item: dict, actions: list[dict]) -> str:
    """대표(주황) 버튼으로 쓸 종류 — 품절이고 구매 가능한 대안이 있으면 대체템."""
    if is_sold_out(item) and any(a["kind"] == "alternative" for a in actions):
        return "alternative"
    return actions[0]["kind"] if actions else "original"


def actions_buttons_html(item: dict, placement: str) -> str:
    """CTA 버튼 묶음 — 대표(주황) 버튼 하나와 보조(테두리) 버튼."""
    actions = cta_actions(item, placement)
    main_kind = primary_kind(item, actions)
    buttons = []
    for act in actions:
        cls = "btn btn-primary" if act["kind"] == main_kind else "btn btn-secondary"
        buttons.append(
            f'<a class="{cls}" href="{e(act["url"])}" rel="{act["rel"]}" target="_blank" '
            f'{ga_link_attrs("click_" + act["kind"] + "_product", item["slug"], act["placement"])}>'
            f'{e(act["label"])} →</a>')
    return "\n          ".join(buttons)


def vs_summary_html(item: dict) -> str:
    """제목 바로 아래 '원본 vs 대체' 3줄 요약 박스."""
    alt = item.get("alternative") or {}
    sold_out = is_sold_out(item)
    alt_price = alt_price_value(item)
    saving = savings_of(item)

    original = f'{item["card_name"]} · {item["price"]}' + (" · 확인 시점 품절" if sold_out else "")
    lines = [("원본", original)]

    if alt.get("url"):
        alt_line = f'{alt["name"]}' + (f' · {won(alt_price)}' if alt_price else "")
        source = item.get("alt_price_source") or ""
        if saving and alt_price:
            alt_line += f' · {savings_phrase(item["price_value"], alt_price)} 절약'
        elif alt_price and alt_price > item["price_value"]:
            alt_line += " · 원본보다 비쌈"
        if source and alt_price:
            alt_line += f' ({source} 기준)'
        lines.append(("대체템", alt_line))
    else:
        lines.append(("대체템", "확인된 대체템 없음"))

    lines.append(("고를 때", item.get("alt_note") or "가격·재고는 판매처에서 확인하세요."))
    rows = "".join(f'<li><span class="vs-k">{e(k)}</span><span class="vs-v">{e(v)}</span></li>'
                   for k, v in lines)
    return f"""<div class="vs-summary">
        <p class="vs-head">원본 vs 대체 · 3줄 요약</p>
        <ul class="vs-lines">{rows}</ul>
      </div>"""


def end_cta_html(item: dict, site: dict) -> str:
    """본문 끝 CTA 재노출 — 글을 다 읽은 사람에게 같은 두 선택지를 다시 준다."""
    actions = cta_actions(item, "end")
    if not actions:
        return ""
    return f"""
    <section class="end-cta" aria-labelledby="end-cta-title">
      <h2 id="end-cta-title">원본과 대체템, 지금 가격으로 확인하기</h2>
      <p class="end-cta-lead">{e(item.get("alt_note") or "가격과 재고는 판매처에서 확인하세요.")}</p>
      <div class="end-cta-buttons">
          {actions_buttons_html(item, "end")}
      </div>
      <p class="end-cta-note">가격 확인일은 본문 표에 적었고, 실제 결제 금액은 판매처에서 확인하세요.</p>
    </section>"""


def sticky_bar_html(item: dict) -> str:
    """모바일 하단 고정 2버튼 바 — 스크롤하면 [원상품 | 대체템]으로 나타난다."""
    actions = cta_actions(item, "sticky")
    if not actions:
        return ""
    main_kind = primary_kind(item, actions)
    buttons = []
    for act in actions:
        cls = "sticky-cta-main" if act["kind"] == main_kind else "sticky-cta-alt"
        buttons.append(
            f'<a class="{cls}" href="{e(act["url"])}" rel="{act["rel"]}" target="_blank" '
            f'{ga_link_attrs("click_" + act["kind"] + "_product", item["slug"], "sticky")}>'
            f'{e(act["short"])}</a>')
    body = "\n      ".join(buttons)
    return f"""<div class="sticky-cta" data-sticky>
      {body}
      <button type="button" class="sticky-cta-close" data-sticky-close aria-label="하단 구매 바 닫기">×</button>
    </div>"""


def alt_price_value(item: dict) -> int | None:
    """비교표의 '가격' 행에서 대체템 가격(숫자)만 뽑는다. 표에 없으면 None.

    items.json의 비교표에 이미 적힌 값을 그대로 읽는다(새 가격을 만들지 않는다).
    """
    alt = item.get("alternative") or {}
    name = alt.get("name")
    if not name:
        return None
    for sec in item.get("sections", []):
        table = sec.get("table") or {}
        head = table.get("head") or []
        if name not in head:
            continue
        col = head.index(name)
        for row in table.get("rows", []):
            if len(row) <= col or row[0].strip() != "가격":
                continue
            match = re.search(r"([\d,]+)\s*원", row[col])
            if match:
                return int(match.group(1).replace(",", ""))
    return None


def savings_phrase(original: int, alt: int) -> str:
    """차액을 '약 5만 원' / '약 8만 7,000원'처럼 읽기 쉬운 단위로 줄인다."""
    diff = original - alt
    if diff <= 0:
        return ""
    if diff < 10000:
        return f"약 {diff:,}원"
    rounded = int(round(diff / 1000)) * 1000
    man, rest = divmod(rounded, 10000)
    if rest == 0:
        return f"약 {man:,}만 원"
    return f"약 {man:,}만 {rest:,}원"


def ga_link_attrs(event: str, slug: str, placement: str) -> str:
    """GA4 클릭 이벤트용 data 속성 — assets/cta.js가 읽어 gtag로 보낸다."""
    return (f'data-ga-event="{event}" data-ga-item="{e(slug)}"'
            f' data-ga-placement="{placement}"')


def cta_pair_html(item: dict) -> str:
    """비교표 바로 아래 CTA — 원본 현재가 / 절약액이 붙은 대체템 버튼을 다시 놓는다."""
    actions = cta_actions(item, "comparison")
    if not actions:
        return ""
    alt = item.get("alternative") or {}
    alt_price = alt_price_value(item)
    saving = savings_of(item)
    lead = item.get("alt_note") or "가격·재고는 판매처에서 확인하세요."
    if alt.get("url") and alt_price:
        lead = f'대체템은 {e(alt["name"])}({won(alt_price)})입니다. ' + lead
    return f"""
    <div class="action-cta">
      <div class="action-cta-buttons">
        {actions_buttons_html(item, "comparison")}
      </div>
      <p class="action-cta-note">{lead} 가격·재고는 판매처에서 확인하세요.</p>
    </div>"""


def is_coupang_link(url: str) -> bool:
    """쿠팡 파트너스·쿠팡 링크인지 — 제휴 고지가 필요한 링크에 sponsored를 붙인다."""
    host = urlsplit(url).netloc.lower()
    return host.endswith("coupang.com")


def other_merchants_html(item: dict, cta: dict) -> str:
    """대표 CTA 아래 '다른 구매처' 한 줄 — 눌러서 갈 수 있는 나머지 구매 링크.

    대표 CTA로 쓰인 링크와 대체템 링크는 빼고, 남은 구매처만 한 줄로 놓는다.
    쿠팡 링크에는 sponsored를 붙이고, 그 밖의 판매처는 외부 링크 속성만 준다.
    """
    skip = {cta.get("url")}
    alt_url = (item.get("alternative") or {}).get("url")
    if alt_url:
        skip.add(alt_url)

    anchors = []
    for link in item.get("links") or []:
        url = link.get("url") or ""
        if not url or url in skip or link.get("kind") == "search":
            continue
        skip.add(url)
        rel = ("sponsored nofollow noopener" if is_coupang_link(url)
               else "nofollow noopener")
        anchors.append(f'<a href="{e(url)}" rel="{rel}" target="_blank">{e(link["label"])}</a>')
    if not anchors:
        return ""
    return '<p class="other-merchants">다른 구매처: ' + " · ".join(anchors) + "</p>"


def video_block_html(item: dict) -> str:
    """📺 관련 방송·리뷰 영상 — 비교표와 2버튼 CTA 아래에만 놓는다(첫 화면 금지).

    items.json의 video 객체는 oEmbed로 존재·임베드 가능을 확인한 영상만 담는다.
    embeddable이 false면 iframe 대신 '공식 영상 보기' 링크 카드로 대체한다(깨진 iframe 금지).
    """
    v = item.get("video") or {}
    vid = v.get("video_id") or ""
    url = v.get("url") or ""
    if not vid or not url:
        return ""

    label = v.get("label") or v.get("title") or "관련 영상"
    title = v.get("title") or label
    channel = v.get("channel") or "YouTube"
    note = v.get("note") or ""
    note_html = f'\n      <p class="video-note">{e(note)}</p>' if note else ""
    source_line = (f'<span class="video-src">{e(channel)} · {e(label)}</span>'
                   f'<a class="video-link" href="{e(url)}" rel="noopener" target="_blank">유튜브에서 보기 ↗</a>')

    if v.get("embeddable") is False:
        media = (f'\n      <div class="video-fallback">\n'
                 f'        <a class="btn btn-secondary" href="{e(url)}" rel="noopener" target="_blank">'
                 f'공식 영상 보기 (YouTube) →</a>\n'
                 f'        <p class="video-note">이 영상은 제작자가 외부 사이트 재생(임베드)을 막아 두어, '
                 f'유튜브에서 직접 볼 수 있도록 링크로 연결합니다.</p>\n      </div>')
    else:
        media = (f'\n      <div class="video-frame">\n'
                 f'        <iframe src="https://www.youtube-nocookie.com/embed/{e(vid)}" '
                 f'title="{e(title)}" loading="lazy" '
                 f'allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" '
                 f'referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>\n'
                 f'      </div>')

    return f"""
    <section class="content-block video-block" id="video">
      <h2>📺 관련 방송·리뷰 영상</h2>
      <p class="direct-answer">방송에 나온 장면이나 제품을 직접 확인할 수 있는 영상입니다. 재생은 눌렀을 때만 시작되고, 영상은 유튜브에서 재생됩니다.</p>
      <figure class="video-figure">{media}
        <figcaption>{source_line}</figcaption>
      </figure>{note_html}
    </section>"""


def faq_html(faq: list[dict]) -> str:
    if not faq:
        return ""
    blocks = []
    for qa in faq:
        blocks.append(
            f'<h3>{e(qa["q"])}</h3>\n      <p>{e(qa["a"])}</p>'
        )
    return "\n      ".join(blocks)


def evidence_html(item: dict) -> str:
    """'정보를 확인한 자료' 목록 — 쿠팡 링크에는 CTA와 같은 규칙으로 sponsored를 붙인다."""
    rows = []
    for src in item.get("evidence", []):
        rel = ("sponsored nofollow noopener" if is_coupang_link(src["url"])
               else "nofollow noopener")
        rows.append(
            f'<li><a href="{e(src["url"])}" rel="{rel}" target="_blank">'
            f'{e(src["title"])}</a> <span class="meta">{e(src.get("date", ""))}</span></li>'
        )
    return "<ul class=\"sources\">" + "".join(rows) + "</ul>"


# --------------------------------------------------------------------------
# shared chrome
# --------------------------------------------------------------------------
def head_block(*, title: str, description: str, canonical: str, prefix: str,
               og_type: str = "website", extra_ld: str = "", og_image: str = "",
               og_image_alt: str = "", og_image_width: int = 1200,
               og_image_height: int = 630, css_href: str | None = None) -> str:
    css = css_href or rel("assets/style.css", prefix)
    og_image_meta = (
        f'\n<meta property="og:image" content="{e(og_image)}">'
        f'\n<meta property="og:image:width" content="{og_image_width}">'
        f'\n<meta property="og:image:height" content="{og_image_height}">'
        + (f'\n<meta property="og:image:alt" content="{e(og_image_alt)}">' if og_image_alt else "")
        if og_image else ""
    )
    return f"""<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{GA4_SNIPPET}
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{e(canonical)}">
<meta name="robots" content="index,follow,max-image-preview:large">
<meta name="theme-color" content="#faf6f0">
<meta name="google-site-verification" content="C6PC1q01i9c7cE46OgwDxXiQ8SWxtNouKp7AMk88hng">
<meta name="naver-site-verification" content="2716c5cb42780069942b8b99d63940747e75ad47">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="방송집템">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{e(canonical)}">{og_image_meta}
<meta property="og:locale" content="ko_KR">
<meta name="twitter:card" content="summary_large_image">
<link rel="alternate" type="application/rss+xml" title="방송집템 새 글" href="{rel("rss.xml", prefix)}">
<link rel="stylesheet" href="{css}">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%23c4553b'/%3E%3Ctext x='16' y='23' font-size='17' text-anchor='middle' fill='%23fff'%3E%EC%A7%91%3C/text%3E%3C/svg%3E">
{extra_ld}"""


def header_html(prefix: str, active: str = "") -> str:
    def nav(href: str, label: str, key: str, extra: str = "") -> str:
        classes = " ".join(x for x in [("active" if active == key else ""), extra] if x)
        cls = f' class="{classes}"' if classes else ""
        return f'<a href="{rel(href, prefix)}"{cls}>{label}</a>'

    # 홈은 어느 깊이에서든 루트 '/' 하나로만 가리킨다('/index.html' 링크 금지 → GA4 경로 중복 방지).
    return f"""<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="/">
      <span class="brand-mark" aria-hidden="true">집</span>
      <span class="brand-text">방송집템<small>방송에 나온 우리 집 아이템</small></span>
    </a>
    <nav class="site-nav" aria-label="주요 메뉴">
      {nav("/", "전체 아이템", "home")}
      {nav("guides/", "가이드", "guides")}
      {nav("/#콘텐츠-원칙", "검증 기준", "method", "nav-method")}
      {nav("about.html", "소개", "about")}
      {nav("contact.html", "문의", "contact")}
    </nav>
  </div>
</header>"""


def footer_html(prefix: str, site: dict) -> str:
    year = BUILD_STAMP[:4]
    return f"""<footer class="site-footer">
  <div class="wrap footer-grid">
    <div>
      <p class="footer-brand">방송집템</p>
      <p class="footer-note">{e(site["tagline"])}<br>TV·유튜브에 나온 생활·주방·가전·캠핑템을 공개 방송 자료와 판매 페이지 기준으로 정리합니다.</p>
    </div>
    <div>
      <p class="footer-head">안내</p>
      <ul>
        <li><a href="{rel("about.html", prefix)}">사이트 소개</a></li>
        <li><a href="{rel("privacy.html", prefix)}">개인정보처리방침</a></li>
        <li><a href="{rel("terms.html", prefix)}">이용약관</a></li>
        <li><a href="{rel("contact.html", prefix)}">문의하기</a></li>
        <li><a href="{rel("rss.xml", prefix)}">RSS</a></li>
      </ul>
    </div>
    <div>
      <p class="footer-head">고지</p>
      <p class="footer-note">이 사이트는 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다. 가격과 재고는 글마다 표에 적은 확인일 기준이며 판매처 사정에 따라 달라집니다.</p>
    </div>
  </div>
  <div class="wrap footer-bottom">
    <p>© {year} 방송집템 · {e(site["domain"])}</p>
    <p>방송 화면 캡처는 쓰지 않으며, 제품 사진은 각 브랜드·공식 판매처가 공개한 제품 이미지를 제품 식별 목적으로만 사용합니다.</p>
  </div>
</footer>"""


# --------------------------------------------------------------------------
# item page
# --------------------------------------------------------------------------
def render_item(item: dict, data: dict) -> str:
    site = data["site"]
    prefix = "../"
    canonical = f'{site["base_url"]}/items/{item["slug"]}.html'
    others = [x for x in data["items"] if x["slug"] != item["slug"]][:3]

    # JSON-LD offers에는 원본 상품 링크를 쓴다(품절이면 정보 페이지).
    cta_primary = item["links"][0]
    sold_out = is_sold_out(item)
    price_flag = ' <span class="price-flag">품절</span>' if sold_out else ""

    # 대표 CTA 아래 '다른 구매처' 한 줄(2번째 이후 링크·공식몰 등).
    hero_actions = cta_actions(item, "hero")
    main_url = hero_actions[0]["url"] if hero_actions else cta_primary["url"]
    other_merchants = other_merchants_html(item, {"url": main_url})
    sticky_bar = sticky_bar_html(item)

    image = item_image(item["slug"])
    image_alt = f'{item["card_name"]} 공식 제품 사진'
    og_image = f'{site["base_url"]}/{image["rel"]}' if image else f'{site["base_url"]}/assets/og-cover.png'
    og_w = image["width"] if image and image["width"] else 1200
    og_h = image["height"] if image and image["height"] else 630

    sections_html = []
    toc_items = []
    # 비교표(대체템) 아래에만 영상 블록을 넣기 위해, 마지막 비교표 위치를 먼저 찾아 둔다.
    video_block = video_block_html(item)
    cmp_indexes = [i for i, s in enumerate(item["sections"])
                   if s.get("table") and is_comparison_table(item, s["table"])]
    last_cmp = cmp_indexes[-1] if cmp_indexes else None
    video_placed = False
    for idx, sec in enumerate(item["sections"], start=1):
        sec_id = f"sec-{idx}"
        toc_items.append(f'<li><a href="#{sec_id}">{e(sec["h2"])}</a></li>')
        parts = [f'<section class="content-block" id="{sec_id}">',
                 f'<h2>{e(sec["h2"])}</h2>',
                 f'<p class="direct-answer">{e(sec["answer"])}</p>']
        for para in sec.get("paras", []):
            parts.append(f"<p>{e(para)}</p>")
        if sec.get("bullets"):
            parts.append("<ul class=\"tight\">" + "".join(
                f"<li>{e(b)}</li>" for b in sec["bullets"]) + "</ul>")
        if sec.get("table"):
            parts.append(table_html(sec["table"]))
            if is_comparison_table(item, sec["table"]):
                parts.append(cta_pair_html(item))
                if video_block and idx - 1 == last_cmp:
                    parts.append(video_block)
                    video_placed = True
        parts.append("</section>")
        sections_html.append("\n".join(parts))

    # 비교표가 없는 아이템은 본문 마지막(첫 화면에서 충분히 아래)에 붙인다.
    if video_block and not video_placed:
        sections_html.append(video_block)

    # 목차는 기본 접힘(<details>) — 첫 화면에서 본문과 CTA를 가리지 않게 한다.
    video_toc = '<li><a href="#video">관련 방송·리뷰 영상</a></li>' if video_block else ""
    toc_count = len(item["sections"]) + (1 if video_block else 0) + 2
    toc = ('<details class="toc" data-toc>'
           f'<summary><span class="toc-title">이 글에서 확인할 내용</span>'
           f'<span class="toc-count">{toc_count}개</span></summary>'
           '<ol>' + "".join(toc_items) + video_toc +
           '<li><a href="#faq">자주 묻는 질문</a></li><li><a href="#sources">정보를 확인한 자료</a></li></ol>'
           '</details>')

    related = "".join(
        f"""<a class="mini-card" href="{e(o["slug"])}.html">
              <span class="badge badge-soft">{e(o["program"])}</span>
              <strong>{e(o["card_name"])}</strong>
              <span class="mini-price">{e(o["price"])}</span>
            </a>""" for o in others)

    # 이 사이트는 상품을 직접 파는 쇼핑몰이 아니라 방송템을 정리·비교하는 정보 페이지다.
    # 그래서 Product/Offer(제품 스니펫·판매자 목록 대상)를 쓰지 않고 Article 중심으로 적는다.
    # 실제로 없는 리뷰·평점·배송·반품 정책은 어떤 형태로도 넣지 않는다.
    article_ld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": item["title"],
        "description": item["description"],
        "image": [og_image],
        "datePublished": BUILD_STAMP,
        "dateModified": BUILD_STAMP,
        "inLanguage": "ko-KR",
        "articleSection": item["category"],
        "keywords": ", ".join(
            k for k in (item["brand"], item["model"], item["program"], item["category"], item["card_name"])
            if k),
        "author": {"@type": "Organization", "name": site["author"]},
        "publisher": {"@type": "Organization", "name": site["name"], "url": site["base_url"]},
        "mainEntityOfPage": {"@type": "WebPage", "@id": canonical},
        "isPartOf": {"@type": "WebSite", "name": site["name"], "url": site["base_url"] + "/"},
        "about": [
            {"@type": "Thing", "name": item["name"]},
            {"@type": "Thing", "name": f'{item["program"]} {item["card_name"]}'},
        ],
        "mentions": [{"@type": "Brand", "name": item["brand"]}],
        "isAccessibleForFree": True,
    }
    breadcrumb_ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "방송집템", "item": site["base_url"] + "/"},
            {"@type": "ListItem", "position": 2, "name": item["category"],
             "item": site["base_url"] + "/#" + quote(item["category"])},
            {"@type": "ListItem", "position": 3, "name": item["card_name"], "item": canonical},
        ],
    }
    faq_ld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": qa["q"],
             "acceptedAnswer": {"@type": "Answer", "text": qa["a"]}}
            for qa in item.get("faq", [])
        ],
    }
    extra_ld = "\n".join(jsonld_script(x) for x in (article_ld, breadcrumb_ld, faq_ld))

    hero_media = ""
    if image:
        hero_media = f"""
        <figure class="item-hero-media{' is-cover' if image['fit'] == 'cover' else ''}{' focal-' + image['focal'] if image['focal'] != 'center' else ''}">
          <img {img_attrs(image, cls='item-hero-img', prefix=prefix, priority=True)} alt="{e(image_alt)}">
          <figcaption>사진: {e(image['credit'])}</figcaption>
        </figure>"""

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
{head_block(title=item["title"], description=item["description"], canonical=canonical,
            prefix=prefix, og_type="article", extra_ld=extra_ld,
            og_image=og_image, og_image_alt=image_alt if image else "",
            og_image_width=og_w, og_image_height=og_h)}
</head>
<body>
<a class="skip" href="#main">본문으로 바로가기</a>
{header_html(prefix)}

<main id="main" class="wrap page">
  <nav class="breadcrumb" aria-label="현재 위치">
    <a href="/">전체 아이템</a>
    <span aria-hidden="true">›</span>
    <a href="/#{e(item["category"])}">{e(item["category"])}</a>
    <span aria-hidden="true">›</span>
    <span aria-current="page">{e(item["card_name"])}</span>
  </nav>

  <article>
    <div class="item-head">
      {disclosure_top_html()}
      <header class="item-hero-head">
        <div class="item-hero">
          <div class="item-hero-copy">
            <div class="badges">
              <span class="badge">{e(item["program"])}</span>
              <span class="badge badge-soft">{e(item["category"])}</span>
              <span class="badge badge-soft">{e(item["episode"])}</span>
            </div>
            <h1>{e(item["h1"])}</h1>
            <p class="lede">{e(item["lede"])}</p>
            {vs_summary_html(item)}
            <aside class="price-disclaimer" role="note">
              <strong>가격 안내</strong>
              <p>가격 확인일은 본문 표에 함께 적었고, 실제 결제 금액은 판매처에서 확인하세요. 아래 내용은 공개 방송 자료와 판매 페이지를 기준으로 정리한 것이며, 제품을 직접 사서 써 본 후기가 아닙니다.</p>
            </aside>
            <div class="vs-actions">
              {actions_buttons_html(item, "hero")}
            </div>
          </div>{hero_media}
        </div>
      </header>

      <div class="price-row">
        <div>
          <p class="price-label">확인된 판매가</p>
          <p class="price-big">{e(item["price"])}{price_flag}</p>
          <p class="price-note">{e(item["price_note"])}</p>
        </div>
      </div>
      {other_merchants}
      {SHARE_BAR}
    </div>

    {toc}

    <div class="article-body">
      {chr(10).join(sections_html)}

      <section class="content-block" id="faq">
        <h2>자주 묻는 질문</h2>
        {faq_html(item.get("faq", []))}
      </section>

      <section class="content-block source-block" id="sources">
        <h2>정보를 확인한 자료</h2>
        <p class="direct-answer">아래 공개 자료와 판매 페이지에서 브랜드·모델명·가격·스펙을 대조했습니다.</p>
        {evidence_html(item)}
        <p class="meta">방송 화면만으로 브랜드를 특정하기 어려운 경우, 방송 직후 여러 정리 글과 판매처의 모델명을 함께 비교했습니다.</p>
      </section>
    </div>

    {end_cta_html(item, site)}

    <section class="related">
      <h2>이런 아이템도 확인해 보세요</h2>
      <div class="mini-grid">{related}</div>
    </section>
  </article>
</main>

{footer_html(prefix, site)}
{sticky_bar}
<script src="{rel("assets/share.js", prefix)}" defer></script>
<script src="{rel("assets/cta.js", prefix)}" defer></script>
</body>
</html>
"""


# --------------------------------------------------------------------------
# index page
# --------------------------------------------------------------------------
def card_alt_chip(item: dict) -> str:
    """홈 카드의 대체템 가격 칩 — 대체템이 확인된 아이템만 표시한다."""
    alt = item.get("alternative") or {}
    alt_price = alt_price_value(item)
    saving = savings_of(item)
    if alt.get("url") and saving and alt_price:
        return f'\n            <p class="card-alt">대체템 {won(alt_price)} · {savings_phrase(item["price_value"], alt_price)} 절약</p>'
    if alt.get("url") and alt_price:
        return f'\n            <p class="card-alt">대체템 {won(alt_price)}</p>'
    if alt.get("url"):
        return '\n            <p class="card-alt">대체템 있음</p>'
    if (item.get("hero_cta") or {}).get("url"):
        return '\n            <p class="card-alt">구매 가능한 대안 있음</p>'
    return ""


def render_index(data: dict) -> str:
    site = data["site"]
    items = data["items"]
    canonical = site["base_url"] + "/"

    cards = []
    for it in items:
        image = item_image(it["slug"])
        media = ""
        body_open = ""
        if image:
            cls = "card-media is-cover" if image["fit"] == "cover" else "card-media"
            if image["fit"] == "cover" and image["focal"] != "center":
                cls += f' focal-{image["focal"]}'
            media = (f'\n            <div class="{cls}">'
                     f'<img {img_attrs(image)} alt="{e(it["card_name"])} 공식 제품 사진">'
                     f'</div>')
            body_open = '\n            <div class="card-body">'
            body_close = "\n            </div>"
        else:
            body_close = ""
        cards.append(f"""<article class="card" data-category="{e(it["category"])}" data-program="{e(it["program"])}" data-text="{e((it['card_name'] + ' ' + it['brand'] + ' ' + it['person'] + ' ' + ' '.join(it['tags'])).lower())}">
          <a class="card-link" href="items/{e(it["slug"])}.html">{media}{body_open}
            <div class="card-top">
              <span class="badge">{e(it["program"])}</span>
              <span class="badge badge-soft">{e(it["category"])}</span>
            </div>
            <h3>{e(it["card_name"])}</h3>
            <p class="card-summary">{e(it["card_summary"])}</p>{card_alt_chip(it)}
            <p class="card-meta">{e(it["person"])} · {e(it["episode"])}</p>
            <p class="card-price">{e(it["price"])}<span>확인 {e(site["price_checked"])}</span></p>{body_close}
          </a>
        </article>""")

    cat_chips = "".join(
        f'<button type="button" class="chip" data-filter="category" data-value="{e(c)}">{e(c)}<span class="chip-count">{sum(1 for i in items if i["category"] == c)}</span></button>'
        for c in data["categories"])
    prog_chips = "".join(
        f'<button type="button" class="chip" data-filter="program" data-value="{e(p)}">{e(p)}<span class="chip-count">{sum(1 for i in items if i["program"] == p)}</span></button>'
        for p in data["programs"])

    list_entries = []
    for idx, it in enumerate(items):
        entry = {"@type": "ListItem", "position": idx + 1, "name": it["card_name"],
                 "url": f'{site["base_url"]}/items/{it["slug"]}.html'}
        im = item_image(it["slug"])
        if im:
            entry["image"] = f'{site["base_url"]}/{im["rel"]}'
        list_entries.append(entry)

    item_list_ld = {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": "방송집템 아이템 목록",
        "itemListElement": list_entries,
    }
    website_ld = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": site["name"],
        "alternateName": "bangsongzip",
        "url": site["base_url"] + "/",
        "description": site["description"],
        "inLanguage": "ko-KR",
        "publisher": {"@type": "Organization", "name": site["name"]},
    }
    extra_ld = jsonld_script(website_ld) + jsonld_script(item_list_ld)

    hero_picks = "".join(
        f'<li><a href="items/{e(it["slug"])}.html"><span class="pick-name">{e(it["card_name"])}</span>'
        f'<span class="pick-meta">{e(it["program"])} · {e(it["price"])}</span></a></li>'
        for it in list(reversed(items))[:3]
    )

    # 검색·필터 결과가 0건일 때 빈 화면 대신 보여 줄 추천 3개.
    empty_picks = "".join(
        f'<li><a href="items/{e(it["slug"])}.html"><strong>{e(it["card_name"])}</strong>'
        f'<span>{e(it["program"])} · {e(it["price"])}</span></a></li>'
        for it in items[:3]
    )

    summary_table = table_html({
        "caption": f"방송집템에 정리된 {len(items)}개 아이템의 프로그램·카테고리·확인 가격입니다.",
        "head": ["아이템", "프로그램", "카테고리", "확인 가격"],
        "rows": [[it["card_name"], it["program"], it["category"], it["price"]] for it in items],
    })

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
{head_block(title=f'{site["name"]} | 방송에 나온 우리 집 생활·주방·가전템',
            description="TV·유튜브에 나온 생활·주방·가전·캠핑템의 브랜드, 실제 가격, 가성비 대체 제품을 표로 한눈에 정리합니다.",
            canonical=canonical, prefix="", extra_ld=extra_ld,
            og_image=f'{site["base_url"]}/assets/og-cover.png')}
</head>
<body>
<a class="skip" href="#main">본문으로 바로가기</a>
{header_html("", "home")}

<main id="main">
  <div class="wrap">
    {disclosure_top_html()}
  </div>
  <section class="hero">
    <div class="wrap hero-inner hero-grid">
      <div class="hero-copy">
      <p class="eyebrow">방송 보고 검색했던 그 물건</p>
      <h1>TV·유튜브에 나온<br>우리 집 생활·주방·가전템</h1>
      <p class="hero-sub">"저 냄비 어디 거지?" 싶었던 순간을 위해, 방송에 나온 제품의 브랜드·모델명·실제 가격과 가성비 대체 제품을 표로 정리했습니다. 방송 회차와 확인 날짜를 함께 적어 두었습니다.</p>
      <div class="hero-search">
        <label for="q" class="sr-only">아이템 검색</label>
        <input id="q" type="search" placeholder="예: 김신영 냄비, 코베아, 선글라스" autocomplete="off">
        <span class="search-hint" id="result-count" aria-live="polite"></span>
      </div>
      <div class="hero-stats">
        <div><strong>{len(items)}</strong><span>정리한 아이템</span></div>
        <div><strong>{len(data["programs"])}</strong><span>방송 프로그램</span></div>
        <div><strong>{len(data["categories"])}</strong><span>카테고리</span></div>
      </div>
      <p class="hero-check">가격 확인일 {e(site["price_checked"])} · 모든 표에 확인 날짜를 함께 적습니다</p>
      </div>
      <aside class="hero-pick" aria-label="최근 추가된 방송템">
        <p class="hero-pick-title">최근 추가된 방송템</p>
        <ol>
          {hero_picks}
        </ol>
        <a class="hero-pick-all" href="#아이템">전체 {len(items)}개 보기 →</a>
      </aside>
    </div>
  </section>

  <section class="wrap finder" aria-label="아이템 찾기">
    <div class="finder-head">
      <h2>프로그램·카테고리로 좁혀 보기</h2>
      <p>검색은 위 검색창에서, 아래 칩으로는 프로그램·카테고리를 골라 볼 수 있습니다.</p>
    </div>
    <div class="chips" role="group" aria-label="카테고리 필터">
      <button type="button" class="chip chip-all is-on" data-filter="reset">전체</button>
      {cat_chips}
    </div>
    <div class="chips" role="group" aria-label="프로그램 필터">
      {prog_chips}
    </div>
  </section>

  <section class="wrap" id="아이템">
    <h2 class="section-title">전체 아이템 <span class="muted">{len(items)}개</span></h2>
    <div class="card-grid" id="cards">
      {chr(10).join(cards)}
    </div>
    <div class="empty-state" id="empty-state" hidden>
      <p class="empty-title">조건에 맞는 아이템이 없습니다.</p>
      <p class="empty-help">다른 검색어로 시도하거나, 아래 아이템부터 둘러보세요.</p>
      <ul class="empty-picks">{empty_picks}</ul>
      <button type="button" class="empty-reset" data-empty-reset>전체 아이템 보기</button>
    </div>
  </section>

  <section class="wrap" id="요약표">
    <h2 class="section-title">전체 아이템 한눈에 보기</h2>
    <p class="table-lead">아래 표는 이 사이트에 정리된 아이템의 프로그램·카테고리·확인 가격을 한 번에 보여 줍니다. 가격은 {e(site["price_checked"])} 판매 페이지 기준입니다.</p>
    {summary_table}
  </section>

  <section class="wrap" id="모음">
    <h2 class="section-title">프로그램·비교 모음 <span class="muted">{len(GUIDE_NAV)}개</span></h2>
    <p class="table-lead">프로그램별로 아이템을 모아 보거나, 고가템과 대체템의 가격 차이를 한 표에서 비교할 수 있습니다. 아래 모음은 아이템 상세 페이지를 프로그램과 가격 두 축으로 다시 묶은 것입니다.</p>
    <div class="mini-grid">{guide_cards("", data)}</div>
  </section>

  <section class="wrap howto" id="콘텐츠-원칙">
    <h2 class="section-title">이 사이트가 정보를 확인하는 방법</h2>
    <div class="howto-grid">
      <div class="howto-card">
        <h3>1. 방송 회차를 먼저 고정합니다</h3>
        <p>프로그램명과 방송 날짜(회차)를 확인하고, 그 장면에 나온 제품을 방송 직후 정리된 여러 자료에서 교차 확인합니다.</p>
      </div>
      <div class="howto-card">
        <h3>2. 브랜드와 모델명을 대조합니다</h3>
        <p>비슷하게 생긴 다른 제품이 많아, 브랜드 공식몰과 판매처의 모델명·구성·크기를 직접 대조합니다. 특정이 어려우면 '정확 일치'가 아니라 '방송에서 확인된 범위'로 적습니다.</p>
      </div>
      <div class="howto-card">
        <h3>3. 가격은 확인 날짜와 함께 적습니다</h3>
        <p>가격은 계속 바뀌므로 확인한 날짜와 정가·할인가를 함께 표기합니다. 표의 가격은 그 날짜의 판매 페이지 기준입니다.</p>
      </div>
      <div class="howto-card">
        <h3>4. 더 싼 대안을 같이 계산합니다</h3>
        <p>비싼 제품에는 용도가 겹치는 실제 판매 제품을 함께 비교합니다. 같은 제품의 가격 대체품이 아니라 '같은 장면을 더 싸게 만드는 방법'입니다.</p>
      </div>
    </div>
  </section>

  <section class="wrap faq-home">
    <h2 class="section-title">자주 묻는 질문</h2>
    <h3>방송에 나온 제품 가격이 지금과 다른 이유는?</h3>
    <p>방송 직후에는 품절이나 가격 급등이 흔합니다. 이 사이트는 글마다 가격 확인 날짜를 적고, 그 날짜의 판매 페이지 금액을 기준으로 씁니다. 구매 전에는 링크된 판매처에서 최종 금액을 확인하세요.</p>
    <h3>링크를 통해 사면 가격이 더 비싸지나요?</h3>
    <p>아니요. 제휴 링크로 구매해도 소비자가 내는 금액은 같고, 사이트가 판매처로부터 일정액의 수수료를 받습니다.</p>
    <h3>같은 제품인데 판매처마다 이름이 다른 이유는?</h3>
    <p>색상·용량·구성이 조금씩 다른 별도 상품으로 등록되기 때문입니다. 글에 적힌 모델명과 크기를 상품 페이지와 대조해 확인하세요.</p>
  </section>
</main>

{footer_html("", site)}
<script>
(function () {{
  var cards = Array.prototype.slice.call(document.querySelectorAll('.card'));
  var chips = Array.prototype.slice.call(document.querySelectorAll('.chip'));
  var input = document.getElementById('q');
  var counter = document.getElementById('result-count');
  var empty = document.getElementById('empty-state');
  var state = {{ category: null, program: null, q: '' }};

  function apply() {{
    var shown = 0;
    cards.forEach(function (card) {{
      var okCat = !state.category || card.dataset.category === state.category;
      var okProg = !state.program || card.dataset.program === state.program;
      var okText = !state.q || card.dataset.text.indexOf(state.q) !== -1;
      var ok = okCat && okProg && okText;
      card.hidden = !ok;
      if (ok) {{ shown++; }}
    }});
    counter.textContent = shown + '개 표시';
    empty.hidden = shown !== 0;
    chips.forEach(function (chip) {{
      var f = chip.dataset.filter;
      var on = (f === 'reset' && !state.category && !state.program)
        || (f === 'category' && chip.dataset.value === state.category)
        || (f === 'program' && chip.dataset.value === state.program);
      chip.classList.toggle('is-on', on);
    }});
  }}

  chips.forEach(function (chip) {{
    chip.addEventListener('click', function () {{
      var f = chip.dataset.filter;
      if (f === 'reset') {{ state.category = null; state.program = null; }}
      if (f === 'category') {{ state.category = state.category === chip.dataset.value ? null : chip.dataset.value; }}
      if (f === 'program') {{ state.program = state.program === chip.dataset.value ? null : chip.dataset.value; }}
      apply();
    }});
  }});
  input.addEventListener('input', function () {{
    state.q = input.value.trim().toLowerCase();
    apply();
  }});
  var emptyReset = document.querySelector('[data-empty-reset]');
  if (emptyReset) {{
    emptyReset.addEventListener('click', function () {{
      state.category = null;
      state.program = null;
      state.q = '';
      input.value = '';
      apply();
    }});
  }}
  apply();
}})();
</script>
</body>
</html>
"""


# --------------------------------------------------------------------------
# guide pages — 프로그램·비교 모음 (/guides/)
# --------------------------------------------------------------------------
GUIDES_DIR = ROOT / "guides"
GUIDE_CATEGORY_ORDER = ("주방", "가전", "생활", "캠핑")

# 모음 페이지 목록: (slug, 메뉴 이름, 짧은 설명). 아이템 수는 데이터에서 계산한다.
GUIDE_NAV = [
    ("nahonsan", "나 혼자 산다", "김신영·김대호·유리·공명의 주방·가전·캠핑·생활템"),
    ("jeonchamsi", "전지적 참견 시점", "이영자·박은영·이국주·채령의 가전·주방·생활템"),
    ("choihwajung-youtube", "최화정 유튜브", "힙시트·수세미·캡슐 표백제"),
    ("value-alternatives", "고가템 vs 대체템", "아이템 가격과 대체템 차액 비교"),
]

GUIDE_PROGRAMS = {
    "nahonsan": "나 혼자 산다",
    "jeonchamsi": "전지적 참견 시점",
    "choihwajung-youtube": "최화정 유튜브",
}

# 고가템 → 대체템. alt_price는 각 아이템 상세 페이지에서 확인한 판매가와 같은 값만 쓴다.
VALUE_PAIRS = [
    {"high": "nothyang-bangjja-jeongol", "alt": "쿡에버 인덕션 통3중 스텐 사각팬", "alt_price": 52600,
     "keeps": "전골·불고기를 담아 끓이는 장면, 인덕션 사용, 식기세척기 세척",
     "loses": "방짜유기 고유의 색과 열전도, 상차림·선물용 가치"},
    {"high": "cuckoo-lowcarb-rice-cooker", "alt": "쿠쿠 마스터셰프 IH 6인용 (CRP-LHTR0610FGWM)", "alt_price": 349400,
     "keeps": "6인용 트윈프레셔 취사, 2기압·무압 조리",
     "loses": "저당 취사(워시다운식, 제조사 표기 약 33%)"},
    {"high": "altenbach-xcucine-4l", "alt": "쉐프윈 304 통5중 스마트쿡커", "alt_price": 100450,
     "keeps": "스테인리스 통5중 냄비, 인덕션 사용, 국·찌개 조리",
     "loses": "저압(압력) 조리 기능과 4L 용량"},
    {"high": "ninja-crispi-airfryer", "alt": "필립스 1000 시리즈 6.2L 에어프라이어", "alt_price": 72490,
     "keeps": "에어프라이 조리, 3.8L보다 큰 6.2L 용량",
     "loses": "유리 용기로 조리 과정을 보는 방식, 용기째 냉장 보관"},
    {"high": "vitalplant-rollpan", "alt": "트루쿡 세라믹 사각팬 세트", "alt_slug": "truecook-square-pan-set", "alt_price": 58650,
     "keeps": "삼겹살·볶음밥을 굽는 넓은 조리면, 인덕션·가스 사용",
     "loses": "모터 회전날개로 고기를 자동으로 뒤집는 기능"},
    {"high": "claymore-selene-lamp", "alt": "크레모아 울트라미니", "alt_price": 50000,
     "keeps": "캠핑 랜턴, 최대 800루멘 밝기, 160g 무게",
     "loses": "유리 갓 디자인과 빛 4가지·브리즈 모드"},
    {"high": "lecreuset-rectangular-plate", "alt": "프렐류드 네오본 직사각 접시", "alt_price": 6080,
     "keeps": "26cm대 직사각 접시, 식기세척기 사용",
     "loses": "스톤웨어 재질과 오븐 사용, 브랜드 색상"},
    {"high": "truecook-square-pan-set", "alt": "러브쿡 멀티핸들 3종 세트", "alt_price": 34900,
     "keeps": "사각 냄비·프라이팬·멀티핸들 구성",
     "loses": "유리뚜껑·실리콘 뚜껑 구성과 마감"},
    {"high": "fiego-hipseat", "alt": "케라타 Hip Go 폴더블 힙시트", "alt_price": 38800,
     "keeps": "허리 부담을 줄이는 힙시트 착용",
     "loses": "순면 100% 소재와 최대 20kg 허용 무게(케라타 15kg)"},
    {"high": "juko-egg-cooker", "alt": "보급형 7구 계란찜기", "alt_price": 7900,
     "keeps": "계란찜·삶은 달걀 조리",
     "loses": "스테인리스 2단 트레이 구성"},
    {"high": "scrubdaddy-mommy", "alt": "스크럽대디 스펀지 대디 4종", "alt_price": 7830,
     "keeps": "설거지용 수세미, 1개당 1,958원",
     "loses": "꽃 모양 곡면 세척 설계"},
    {"high": "joart-half-tree", "alt": "YGGDRAVA 크리스마스 하프벽트리 풀세트", "alt_price": 17890,
     "keeps": "벽에 거는 하프(반쪽) 트리, 전구·장식 풀세트",
     "loses": "1M·1.5M 높이와 스탠딩·창가·쇼윈도 4WAY 설치"},
    {"high": "retro-phone-handset", "alt": "자유생활 레트로 USB-C 전화기", "alt_price": 9900,
     "keeps": "USB-C 유선 수화기 통화, 로켓배송",
     "loses": "모델명 UB-RT1·KC 인증 표기와 8색 구성(자유생활 4색), 확인된 사용 후기"},
]

# 더 싼 대체템이 확인되지 않은 아이템
VALUE_NO_ALT = {
    "kovea-xon-burner": "확인된 더 싼 대체템 없음",
    "kapka-mindpop-pan": "2만 원대 — 자체가 최저가",
    "comet-yangen-pot": "인덕션용 20cm 냄비 16,080원(더 비쌈)",
    "daiso-cateye-sunglasses": "확인된 더 싼 대체템 없음",
    "lavikit-soktubl-capsule": "표백제 대체템 없음(세탁세제는 용도가 다름)",
}


def program_items(data: dict, program: str) -> list[dict]:
    """한 프로그램의 아이템을 확인 가격이 높은 순서로 돌려준다."""
    return sorted((it for it in data["items"] if it["program"] == program),
                  key=lambda it: it["price_value"], reverse=True)


def guide_count(slug: str, data: dict) -> int:
    program = GUIDE_PROGRAMS.get(slug)
    if program:
        return sum(1 for it in data["items"] if it["program"] == program)
    return len(data["items"])


def category_phrase(items: list[dict]) -> str:
    counts = {c: sum(1 for it in items if it["category"] == c) for c in GUIDE_CATEGORY_ORDER}
    return ", ".join(f"{c} {n}개" for c, n in counts.items() if n)


def person_phrase(items: list[dict]) -> str:
    order: list[str] = []
    for it in items:
        if it["person"] not in order:
            order.append(it["person"])
    return ", ".join(f'{p} {sum(1 for it in items if it["person"] == p)}개' for p in order)


def price_range(items: list[dict]) -> str:
    return f'{min(it["price_value"] for it in items):,}원부터 {max(it["price_value"] for it in items):,}원까지'


def short(text: str, limit: int = 140) -> str:
    """설명문을 문장 경계에서 줄인다(숫자 중간에서 끊기지 않게)."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    head = text[:limit]
    cut = max(head.rfind("다. "), head.rfind(". "))
    if cut >= limit * 0.4:
        return head[:cut + 1]
    cut = head.rfind(" ")
    return (head[:cut] if cut > 0 else head).rstrip() + "…"


def grid_table(caption: str, head: list[str], rows: list[list[str]], *, cls: str = "guide-table") -> str:
    """셀에 링크 같은 HTML을 그대로 넣는 표. head·caption은 텍스트로 escape한다."""
    thead = "".join(f'<th scope="col">{e(h)}</th>' for h in head)
    body_rows = []
    for row in rows:
        cells = []
        for i, cell in enumerate(row):
            if i == 0:
                cells.append(f'<th scope="row">{cell}</th>')
            else:
                cells.append(f"<td>{cell}</td>")
        body_rows.append("<tr>" + "".join(cells) + "</tr>")
    return f"""
    <figure class="data-figure {cls}">
      <figcaption>{e(caption)}</figcaption>
      <div class="table-wrap">
        <table>
          <thead><tr>{thead}</tr></thead>
          <tbody>{''.join(body_rows)}</tbody>
        </table>
      </div>
    </figure>"""


def guide_item_table(items: list[dict], *, prefix: str, caption: str) -> str:
    rows = []
    for it in items:
        rows.append([
            f'<a href="{prefix}items/{it["slug"]}.html">{e(it["card_name"])}</a>',
            e(it["person"]),
            e(it["episode"]),
            e(it["category"]),
            e(it["price"]),
        ])
    return grid_table(caption, ["아이템", "출연자", "방송", "카테고리", "확인 가격"], rows)


def guide_item_details(items: list[dict], *, prefix: str) -> str:
    blocks = []
    for it in items:
        blocks.append(
            f'      <h3><a href="{prefix}items/{it["slug"]}.html">{e(it["card_name"])}</a></h3>\n'
            f'      <p>{e(it["card_summary"])}</p>\n'
            f'      <p>{e(short(it["price_note"]))}</p>\n'
            f'      <p class="meta">확인 가격 {e(it["price"])} · {e(it["person"])} · {e(it["episode"])}</p>'
        )
    return "\n".join(blocks)


def same_episode_notes(items: list[dict]) -> str:
    """같은 방송 회차에서 두 개 이상 나온 아이템을 짚어 준다."""
    groups: dict[str, list[str]] = {}
    for it in items:
        groups.setdefault(it["episode"], []).append(it["card_name"])
    rows = [f"<li>{e(epi)} — {e(', '.join(names))}</li>"
            for epi, names in groups.items() if len(names) > 1]
    if not rows:
        return ""
    return ('<p>같은 방송 회차에서 두 개 이상 나온 아이템도 있습니다.</p>'
            f'<ul class="tight">{"".join(rows)}</ul>')


def guide_toc(entries: list[tuple[str, str]]) -> str:
    rows = "".join(f'<li><a href="#{anchor}">{e(label)}</a></li>' for anchor, label in entries)
    return ('<nav class="toc" aria-labelledby="toc-title"><p id="toc-title">이 페이지에서 확인할 내용</p>'
            f"<ol>{rows}</ol></nav>")


def guide_cards(prefix: str, data: dict, *, flat: bool = False) -> str:
    cards = []
    for slug, nav, blurb in GUIDE_NAV:
        href = f"{slug}.html" if flat else f"{prefix}guides/{slug}.html"
        cards.append(
            f'<a class="mini-card" href="{href}">\n'
            f'              <span class="badge badge-soft">모음</span>\n'
            f'              <strong>{e(nav)}</strong>\n'
            f'              <span class="mini-price">{e(blurb)} · {guide_count(slug, data)}개</span>\n'
            f'            </a>'
        )
    return "".join(cards)


def guide_related(current: str, *, prefix: str) -> str:
    cards = []
    for slug, nav, blurb in GUIDE_NAV:
        if slug == current:
            continue
        cards.append(
            f'<a class="mini-card" href="{prefix}guides/{slug}.html">\n'
            f'              <span class="badge badge-soft">모음</span>\n'
            f'              <strong>{e(nav)}</strong>\n'
            f'              <span class="mini-price">{e(blurb)}</span>\n'
            f'            </a>'
        )
    cards.append(
        f'<a class="mini-card" href="/">\n'
        f'              <span class="badge badge-soft">전체</span>\n'
        f'              <strong>전체 아이템 목록</strong>\n'
        f'              <span class="mini-price">프로그램·카테고리 필터로 찾기</span>\n'
        f'            </a>'
    )
    return ('<section class="related"><h2>다른 모음도 확인해 보세요</h2>'
            f'<div class="mini-grid">{"".join(cards)}</div></section>')


def guide_ld(*, site: dict, canonical: str, title: str, description: str,
             items: list[dict], faq: list[dict]) -> list[dict]:
    collection = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": title,
        "description": description,
        "url": canonical,
        "inLanguage": "ko-KR",
        "isPartOf": {"@type": "WebSite", "name": site["name"], "url": site["base_url"] + "/"},
        "mainEntity": {
            "@type": "ItemList",
            "numberOfItems": len(items),
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": it["card_name"],
                 "url": f'{site["base_url"]}/items/{it["slug"]}.html'}
                for i, it in enumerate(items)
            ],
        },
    }
    breadcrumb = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "방송집템", "item": site["base_url"] + "/"},
            {"@type": "ListItem", "position": 2, "name": "프로그램·비교 모음",
             "item": site["base_url"] + "/guides/"},
            {"@type": "ListItem", "position": 3, "name": title, "item": canonical},
        ],
    }
    faq_ld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": qa["q"],
             "acceptedAnswer": {"@type": "Answer", "text": qa["a"]}}
            for qa in faq
        ],
    }
    return [collection, breadcrumb, faq_ld]


def render_guide(*, slug: str, data: dict, title: str, description: str, h1: str,
                 badges: str, lede: str, intro: str, lead_q: str, lead_answer: str,
                 toc: list[tuple[str, str]], sections: list[tuple[str, str, str]],
                 faq: list[dict], items: list[dict]) -> str:
    site = data["site"]
    prefix = "../"
    canonical = f'{site["base_url"]}/guides/{slug}.html'
    extra_ld = "\n".join(jsonld_script(x) for x in guide_ld(
        site=site, canonical=canonical, title=title, description=description, items=items, faq=faq))
    section_html = "\n".join(
        f'      <section class="content-block" id="{anchor}">\n'
        f'        <h2>{e(heading)}</h2>\n'
        f'        {inner}\n'
        f'      </section>'
        for anchor, heading, inner in sections
    )
    price_note = (
        '<aside class="price-disclaimer" role="note"><strong>가격 안내</strong>'
        f'<p>이 페이지의 가격은 {e(site["price_checked"])} 판매 페이지 기준이며 판매처 사정에 따라 달라집니다. '
        '아이템 상세 페이지의 구매 링크는 쿠팡 파트너스 등 제휴 링크를 포함하며, '
        '링크를 통해 구매해도 소비자가 내는 금액은 달라지지 않습니다.</p></aside>'
    )
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
{head_block(title=title, description=description, canonical=canonical, prefix=prefix,
            og_type="website", extra_ld=extra_ld,
            og_image=f'{site["base_url"]}/assets/og-cover.png',
            og_image_alt="방송집템 프로그램·비교 모음")}
</head>
<body>
<a class="skip" href="#main">본문으로 바로가기</a>
{header_html(prefix, "guides")}

<main id="main" class="wrap page">
  <nav class="breadcrumb" aria-label="현재 위치">
    <a href="/">전체 아이템</a>
    <span aria-hidden="true">›</span>
    <a href="../guides/">프로그램·비교 모음</a>
    <span aria-hidden="true">›</span>
    <span aria-current="page">{e(h1)}</span>
  </nav>

  <article>
    {disclosure_top_html()}

    <header class="item-head">
      <div class="badges">{badges}</div>
      <h1>{e(h1)}</h1>
      <p class="lede">{e(lede)}</p>
    </header>

    {price_note}

    {guide_toc(toc)}

    <div class="article-body">
      <section class="content-block" id="요약">
        <h2>{e(lead_q)}</h2>
        <p class="direct-answer">{e(lead_answer)}</p>
        <p>{e(intro)}</p>
      </section>
{section_html}

      <section class="content-block" id="faq">
        <h2>자주 묻는 질문</h2>
        {faq_html(faq)}
      </section>
    </div>

    {SHARE_BAR}
  </article>

  {guide_related(slug, prefix=prefix)}
</main>

{footer_html(prefix, site)}
<script src="{rel("assets/share.js", prefix)}" defer></script>
</body>
</html>
"""


def render_guide_hub(data: dict) -> str:
    site = data["site"]
    total = len(data["items"])
    canonical = f'{site["base_url"]}/guides/'
    title = "프로그램·비교 모음 | 방송집템"
    description = "나 혼자 산다·전지적 참견 시점·최화정 유튜브 아이템을 프로그램별로, 고가템과 대체템으로 묶어 정리한 모음입니다."
    rows = []
    for slug, nav, blurb in GUIDE_NAV:
        rows.append([f'<a href="{slug}.html">{e(nav)}</a>', e(blurb), f"{guide_count(slug, data)}개"])
    table = grid_table(
        f"방송집템의 모음 페이지 {len(GUIDE_NAV)}개와 각 페이지에서 다루는 아이템 수입니다.",
        ["모음", "다루는 내용", "아이템 수"], rows)
    faq = [
        {"q": "모음 페이지와 아이템 상세 페이지는 무엇이 다른가요?",
         "a": "상세 페이지는 제품 하나의 스펙·가격·구매평·대체템을 정리하고, 모음 페이지는 프로그램이나 가격 축으로 여러 아이템을 한 표에 모아 비교합니다."},
        {"q": "아이템이 추가되면 모음 페이지도 바뀌나요?",
         "a": "네. 아이템 데이터를 고쳐 사이트를 다시 만들면 이 모음 페이지의 표와 링크, 사이트맵이 함께 갱신됩니다."},
        {"q": "모음 페이지가 없는 프로그램도 있나요?",
         "a": "편스토랑은 아이템이 1개(놋향 방짜유기 전골판)뿐이라 별도 페이지 대신 '고가템 vs 대체템' 비교표에 넣었습니다. 아이템이 더 모이면 프로그램별 페이지로 만듭니다."},
    ]
    extra_ld = "\n".join(jsonld_script(x) for x in guide_ld(
        site=site, canonical=canonical, title=title, description=description,
        items=data["items"], faq=faq))
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
{head_block(title=title, description=description, canonical=canonical, prefix="../",
            extra_ld=extra_ld, og_image=f'{site["base_url"]}/assets/og-cover.png',
            og_image_alt="방송집템 프로그램·비교 모음")}
</head>
<body>
<a class="skip" href="#main">본문으로 바로가기</a>
{header_html("../", "guides")}

<main id="main" class="wrap page">
  <nav class="breadcrumb" aria-label="현재 위치">
    <a href="/">전체 아이템</a>
    <span aria-hidden="true">›</span>
    <span aria-current="page">프로그램·비교 모음</span>
  </nav>

  <article>
    {disclosure_top_html()}

    <header class="item-head">
      <div class="badges">
        <span class="badge">모음</span>
        <span class="badge badge-soft">프로그램 {len(GUIDE_PROGRAMS)}개</span>
        <span class="badge badge-soft">아이템 {total}개</span>
      </div>
      <h1>프로그램·비교 모음</h1>
      <p class="lede">프로그램별로 아이템을 모아 보고, 고가템과 대체템의 가격 차이를 한 표에서 비교할 수 있게 정리했습니다.</p>
    </header>

    <aside class="price-disclaimer" role="note"><strong>가격 안내</strong>
      <p>모든 모음의 가격은 {e(site["price_checked"])} 판매 페이지 기준입니다. 아이템 상세 페이지의 구매 링크는 쿠팡 파트너스 등 제휴 링크를 포함합니다.</p>
    </aside>

    {guide_toc([("모음표", "모음 페이지 목록"), ("프로그램별", "프로그램별 모음"), ("비교", "고가템 vs 대체템"), ("쓰는법", "읽는 순서"), ("faq", "자주 묻는 질문")])}

    <div class="article-body">
      <section class="content-block" id="요약">
        <h2>모음 페이지에는 무엇이 있나?</h2>
        <p class="direct-answer">프로그램별 모음 {len(GUIDE_PROGRAMS)}개와 가격 비교 1개, 모두 {len(GUIDE_NAV)}개입니다. 아이템 상세 페이지 {total}개를 프로그램과 가격 두 축으로 다시 묶었습니다.</p>
        <p>아이템 상세 페이지는 제품 하나를 깊게 보고, 모음 페이지는 여러 제품을 같은 기준으로 나란히 봅니다. 방송을 보다가 궁금해진 제품이 어느 페이지에 있는지 모를 때는 프로그램별 모음에서 회차와 출연자를 찾고, 가격이 부담스러우면 비교표에서 대체템을 함께 확인하는 순서가 빠릅니다.</p>
      </section>

      <section class="content-block" id="모음표">
        <h2>모음 페이지 목록</h2>
        <p>아래 표는 모음 페이지마다 다루는 프로그램·아이템과 아이템 수를 정리한 것입니다. 모음 이름을 누르면 해당 페이지로 이동합니다.</p>
        {table}
      </section>

      <section class="content-block" id="프로그램별">
        <h2>프로그램별 모음</h2>
        <p class="direct-answer">TV 예능 2개(나 혼자 산다·전지적 참견 시점)와 유튜브 채널 1개(최화정 유튜브)를 프로그램 단위로 묶었습니다.</p>
        <p>프로그램별 페이지에서는 출연자가 쓴 제품의 방송 회차, 확인 가격, 카테고리별 선택 기준을 한 표에서 보고, 아이템별로 무엇이 화제였는지 짧게 확인할 수 있습니다. 방송 한 회에서 두 제품이 함께 나온 경우도 표시해 두었습니다.</p>
        <div class="mini-grid">{guide_cards("", data, flat=True)}</div>
      </section>

      <section class="content-block" id="비교">
        <h2>고가템 vs 대체템</h2>
        <p class="direct-answer">{total}개 아이템을 확인 가격 순서로 세우고, 같은 장면을 더 싸게 만드는 대체템이 있는지 함께 적었습니다.</p>
        <p>대체템은 같은 제품의 가격 대체품이 아니라 용도가 겹치는 다른 제품입니다. 그래서 비교표에는 '무엇이 대체되고 무엇이 대체되지 않는지'를 같이 적었습니다. 대체템이 확인되지 않은 제품은 그 사실을 그대로 표시했습니다.</p>
        <p><a class="btn btn-primary" href="value-alternatives.html">가격 비교표 보기 →</a></p>
      </section>

      <section class="content-block" id="쓰는법">
        <h2>모음 페이지를 쓰는 순서</h2>
        <ol class="tight">
          <li><strong>프로그램을 고릅니다.</strong> 방송 이름을 알고 있으면 프로그램별 모음이 가장 빠릅니다.</li>
          <li><strong>표에서 회차와 가격을 확인합니다.</strong> 같은 제품이라도 색상·용량·구성이 다르면 가격이 달라집니다.</li>
          <li><strong>상세 페이지에서 스펙과 구매평을 봅니다.</strong> 표에는 가격과 한 줄 설명만 있습니다.</li>
          <li><strong>대체템과 비교합니다.</strong> 기능을 포기해도 되는지, 아니면 원제품이어야 하는지 판단합니다.</li>
        </ol>
      </section>

      <section class="content-block" id="faq">
        <h2>자주 묻는 질문</h2>
        {faq_html(faq)}
      </section>
    </div>
  </article>

  <section class="related"><h2>전체 아이템 보기</h2><div class="mini-grid">
    <a class="mini-card" href="/"><span class="badge badge-soft">전체</span><strong>전체 아이템 {total}개</strong><span class="mini-price">프로그램·카테고리 필터와 검색</span></a>
  </div></section>
</main>

{footer_html("../", site)}
</body>
</html>
"""


def render_guide_nahonsan(data: dict) -> str:
    items = program_items(data, "나 혼자 산다")
    site = data["site"]
    n = len(items)
    under = sum(1 for it in items if it["price_value"] <= 100000)
    names = "·".join(dict.fromkeys(it["person"] for it in items))
    crit_text = {
        "주방": "인덕션·가스 등 집 열원 지원 여부, 지름과 용량, 법랑·코팅 관리 방식",
        "가전": "인원수(6인용 등)와 조리 기능, 설치 공간과 무게",
        "생활": "오븐·식기세척기 사용 가능 여부, 보관 공간",
        "캠핑": "밝기(루멘)와 무게, 충전 방식",
    }
    crit_rows = [[c, f'{sum(1 for it in items if it["category"] == c)}개', crit_text[c]]
                 for c in GUIDE_CATEGORY_ORDER if any(it["category"] == c for it in items)]
    sections = [
        ("표", "나 혼자 산다 아이템 한눈에 보기",
         f'<p>아래 표는 이 프로그램에 나온 {n}개 아이템을 확인 가격이 높은 순서로 정리한 것입니다. '
         f'가격은 {e(site["price_checked"])} 판매 페이지 기준입니다.</p>'
         + same_episode_notes(items)
         + guide_item_table(items, prefix="../",
                            caption=f"나 혼자 산다에 나온 아이템 {n}개의 출연자·방송 회차·카테고리·확인 가격입니다.")),
        ("아이템", "아이템별로 무엇이 화제였나",
         '<p>각 아이템이 방송에서 어떤 장면으로 소개됐고, 지금 확인되는 판매가와 구성이 어떻게 되는지 짧게 정리했습니다. '
         '제품명을 누르면 스펙·구매평·대체템까지 정리한 상세 페이지로 이동합니다.</p>'
         + guide_item_details(items, prefix="../")),
        ("기준", "카테고리별로 무엇을 확인하고 고르나",
         '<p>같은 프로그램 아이템이라도 카테고리마다 먼저 볼 지점이 다릅니다. 아래 표는 이 페이지에 모인 아이템을 기준으로 정리한 것입니다.</p>'
         + grid_table("나 혼자 산다 아이템을 카테고리별로 고를 때 확인할 항목입니다.",
                      ["카테고리", "아이템 수", "고를 때 확인할 점"], crit_rows)),
        ("대체템", "같은 장면을 더 싸게 만들려면",
         '<p>대체 제품과의 차액이 큰 아이템부터 보겠습니다. 알텐바흐 엑스쿠첸 저압냄비(205,000원)는 저압 조리 기능을 포기하면 절반 가격대 스테인리스 냄비로 바꿀 수 있고, '
         '바이탈플랜트 롤팬(109,800원)은 트루쿡 세라믹 사각팬 세트(58,650원)로 5만 원가량 줄어듭니다. 다만 롤팬의 자동 뒤집기 기능은 대체 제품에 없습니다.</p>'
         '<p>쿠쿠 저당 밥솥(419,000원)은 같은 브랜드의 저당 기능 없는 6인용 모델이 349,400원이라 차이가 7만 원가량입니다. '
         '저당 취사를 매일 쓰지 않는다면 이 차이를 기준으로 고를 수 있습니다.</p>'
         f'<p>아이템 {len(data["items"])}개 전체의 대체템 차액은 '
         '<a href="../guides/value-alternatives.html">고가템 vs 대체템 비교표</a>에 모았습니다.</p>'),
    ]
    faq = [
        {"q": "나 혼자 산다에 나온 냄비는 모두 같은 브랜드인가요?",
         "a": "아니요. 바이탈플랜트 롤팬, 알텐바흐 엑스쿠첸, 캅카 마인드팝, 코멧 양은냄비까지 서로 다른 브랜드입니다. 회차와 장면이 다르므로 표의 방송 열을 함께 확인하세요."},
        {"q": "방송에 나온 가격 그대로 살 수 있나요?",
         f"a": f"대부분 아닙니다. 방송 직후에는 품절과 가격 변동이 크고, 이 페이지의 가격은 {site['price_checked']} 판매 페이지 기준입니다. 쿠폰과 카드 할인에 따라 실제 결제액은 달라집니다."},
        {"q": "이 프로그램 아이템만 모아 보려면?",
         "a": "이 페이지가 그 목록입니다. 전체 아이템 화면에서 '나 혼자 산다' 칩을 눌러도 같은 목록을 볼 수 있습니다."},
        {"q": "가격이 낮은 것부터 보려면?",
         "a": "아이템 상세 페이지에는 대체템과의 차액이 함께 적혀 있습니다. 먼저 예산을 정하고, 표에서 가격이 낮은 쪽부터 상세 페이지를 확인하는 편이 빠릅니다."},
    ]
    badges = (f'<span class="badge">모음</span><span class="badge badge-soft">나 혼자 산다</span>'
              f'<span class="badge badge-soft">아이템 {n}개</span>')
    # 출연자가 늘어날수록 description이 80자를 넘으므로, 넘칠 때만 이름을 줄인다.
    desc_parts = names.split("·")
    desc = f"나 혼자 산다에 나온 {names}의 주방·가전·캠핑·생활템 {n}개를 방송 회차·가격과 함께 비교합니다."
    while len(desc) > 80 and len(desc_parts) > 1:
        desc_parts.pop()
        joined = "·".join(desc_parts) + (" 등" if len(desc_parts) < len(names.split("·")) else "")
        desc = f"나 혼자 산다에 나온 {joined}의 주방·가전·캠핑·생활템 {n}개를 방송 회차·가격과 함께 비교합니다."
    return render_guide(
        slug="nahonsan", data=data,
        title="나 혼자 산다 출연진 주방·가전·캠핑템 총정리",
        description=desc,
        h1=f"나 혼자 산다에 나온 주방·가전·캠핑템 {n}개 총정리",
        badges=badges,
        lede=f"{names}의 주방·가전·생활·캠핑 아이템 {n}개를 방송 회차와 확인 가격, 상세 페이지 링크로 묶었습니다.",
        intro=f"가격대는 {price_range(items)}이고, 10만 원 이하가 {under}개입니다.",
        lead_q="나 혼자 산다에 나온 주방·가전템은 무엇이 있나?",
        lead_answer=f"{n}개입니다. {category_phrase(items)}이고, 출연자별로는 {person_phrase(items)}입니다.",
        toc=[("요약", "한 줄 요약"), ("표", "아이템 표"), ("아이템", "아이템별 정리"),
             ("기준", "고르는 기준"), ("대체템", "대체템"), ("faq", "자주 묻는 질문")],
        sections=sections, faq=faq, items=items)


def render_guide_jeonchamsi(data: dict) -> str:
    items = program_items(data, "전지적 참견 시점")
    site = data["site"]
    n = len(items)
    under = sum(1 for it in items if it["price_value"] <= 100000)
    names = "·".join(dict.fromkeys(it["person"] for it in items))
    crit_text = {
        "가전": "용량과 조리 모드, 유리 용기 등 세척 방식, 설치 공간",
        "주방": "구성품(팬·냄비·뚜껑)과 열원 지원, 코팅 관리",
        "캠핑": "화력과 무게, 가스 용량, 실내 사용 가능 여부",
        "생활": "사용 개월 수·허용 무게·세탁 방식, 성분과 사용 시간",
    }
    crit_rows = [[c, f'{sum(1 for it in items if it["category"] == c)}개', crit_text[c]]
                 for c in GUIDE_CATEGORY_ORDER if any(it["category"] == c for it in items)]
    sections = [
        ("표", "전지적 참견 시점 아이템 한눈에 보기",
         f'<p>아래 표는 이 프로그램에 나온 {n}개 아이템을 확인 가격이 높은 순서로 정리한 것입니다. '
         f'가격은 {e(site["price_checked"])} 판매 페이지 기준입니다.</p>'
         + same_episode_notes(items)
         + guide_item_table(items, prefix="../",
                            caption=f"전지적 참견 시점에 나온 아이템 {n}개의 출연자·방송 회차·카테고리·확인 가격입니다.")),
        ("아이템", "아이템별로 무엇이 화제였나",
         '<p>방송에서 어떤 장면에 나왔는지, 지금 확인되는 가격과 구성은 어떤지 짧게 정리했습니다. 제품명을 누르면 상세 페이지로 이동합니다.</p>'
         + guide_item_details(items, prefix="../")),
        ("기준", "카테고리별로 무엇을 확인하고 고르나",
         '<p>이 프로그램 아이템은 가전 비중이 높습니다. 가전은 용량과 세척 방식, 캠핑은 화력과 무게를 먼저 봅니다.</p>'
         + grid_table("전지적 참견 시점 아이템을 카테고리별로 고를 때 확인할 항목입니다.",
                      ["카테고리", "아이템 수", "고를 때 확인할 점"], crit_rows)),
        ("대체템", "같은 장면을 더 싸게 만들려면",
         '<p>닌자 크리스피(159,230원)는 필립스 1000 시리즈 6.2L(72,490원)로 바꾸면 8만 6천 원가량 줄지만, 유리 용기로 조리 과정을 보는 방식은 포기해야 합니다.</p>'
         '<p>트루쿡 사각팬 세트(58,650원)는 러브쿡 멀티핸들 3종 세트(34,900원)로, 주코 계란찜기(34,500원)는 보급형 7구 계란찜기(7,900원)로 낮출 수 있습니다. '
         '코베아 엑스온 버너는 같은 용도의 더 싼 대체 제품이 확인되지 않았습니다. '
         '채령의 찜질방 때비누(39,410원)는 르세라이 블랙솝 100g(11,060원)으로 낮출 수 있습니다.</p>'
         '<p>아이템 전체의 대체템 차액은 <a href="../guides/value-alternatives.html">고가템 vs 대체템 비교표</a>에 모았습니다.</p>'),
    ]
    faq = [
        {"q": "전지적 참견 시점 403회에 나온 팬과 버너는 같은 회차인가요?",
         "a": "네. 트루쿡 세라믹 사각팬 세트와 코베아 엑스온 버너 모두 403회(2026년 6월 20일 방송)에서 박은영 셰프가 사용한 것으로 정리됐습니다."},
        {"q": "유리 용기 에어프라이어가 바스켓형보다 좋은가요?",
         "a": "조리 과정이 보이고 용기째 냉장 보관할 수 있는 점이 장점이지만, 바스켓형보다 무겁고 가격이 높습니다. 필립스 1000 시리즈 6.2L가 72,490원으로 닌자 크리스피의 절반 이하입니다."},
        {"q": "가격이 글과 다를 수 있나요?",
         f"a": f"네. 이 페이지의 가격은 {site['price_checked']} 판매 페이지 기준입니다. 방송 직후에는 품절과 가격 변동이 흔하므로 구매 전 판매처에서 최종 금액을 확인하세요."},
    ]
    badges = (f'<span class="badge">모음</span><span class="badge badge-soft">전지적 참견 시점</span>'
              f'<span class="badge badge-soft">아이템 {n}개</span>')
    return render_guide(
        slug="jeonchamsi", data=data,
        title="전지적 참견 시점 화제 생활·주방·가전템 정리",
        description=f"전지적 참견 시점에 나온 {names}의 가전·주방·생활템 {n}개를 가격·스펙과 함께 정리했습니다.",
        h1=f"전지적 참견 시점에 나온 주방·가전·캠핑템 {n}개",
        badges=badges,
        lede=f"이영자의 에어프라이어, 박은영 셰프의 사각팬과 버너, 이국주의 계란찜기, 채령의 찜질방 때비누까지. {names}의 아이템 {n}개를 모았습니다.",
        intro=f"가격대는 {price_range(items)}이고, 10만 원 이하가 {under}개입니다.",
        lead_q="전지적 참견 시점에 나온 아이템은 무엇이 있나?",
        lead_answer=f"{n}개입니다. {category_phrase(items)}이고, 출연자별로는 {person_phrase(items)}입니다.",
        toc=[("요약", "한 줄 요약"), ("표", "아이템 표"), ("아이템", "아이템별 정리"),
             ("기준", "고르는 기준"), ("대체템", "대체템"), ("faq", "자주 묻는 질문")],
        sections=sections, faq=faq, items=items)


def render_guide_choihwajung(data: dict) -> str:
    items = program_items(data, "최화정 유튜브")
    site = data["site"]
    n = len(items)
    names = "·".join(dict.fromkeys(it["person"] for it in items))
    crit_text = {
        "생활": "허용 무게·사용 연령, 소재와 세탁 방식",
        "주방": "1개당 가격과 교체 주기, 재질과 그릇 손상 여부",
        "가전": "용량과 소비전력, 설치 공간",
    }
    crit_rows = [[c, f'{sum(1 for it in items if it["category"] == c)}개', crit_text[c]]
                 for c in GUIDE_CATEGORY_ORDER if any(it["category"] == c for it in items)]
    sections = [
        ("표", "최화정 유튜브 아이템 한눈에 보기",
         f'<p>아래 표는 최화정 유튜브에 나온 {n}개 아이템을 확인 가격이 높은 순서로 정리한 것입니다. '
         f'가격은 {e(site["price_checked"])} 판매 페이지 기준입니다.</p>'
         + same_episode_notes(items)
         + guide_item_table(items, prefix="../",
                            caption=f"최화정 유튜브에 나온 아이템 {n}개의 출연자·영상 시점·카테고리·확인 가격입니다.")),
        ("아이템", "아이템별로 무엇이 화제였나",
         '<p>영상에서 어떤 용도로 소개됐는지, 지금 확인되는 가격과 구성은 어떤지 짧게 정리했습니다. 제품명을 누르면 상세 페이지로 이동합니다.</p>'
         + guide_item_details(items, prefix="../")),
        ("기준", "카테고리별로 무엇을 확인하고 고르나",
         '<p>이 채널 아이템은 생활용품 비중이 높습니다. 가격이 낮은 대신 쓰임이 좁을 수 있어, 실제로 몇 번 쓸지 먼저 따져 보는 편이 좋습니다.</p>'
         + grid_table("최화정 유튜브 아이템을 카테고리별로 고를 때 확인할 항목입니다.",
                      ["카테고리", "아이템 수", "고를 때 확인할 점"], crit_rows)),
        ("대체템", "같은 장면을 더 싸게 만들려면",
         '<p>피에고 순면 힙시트(43,200원)는 케라타 Hip Go 폴더블 힙시트(38,800원)와 4,400원 차이입니다. 차이가 크지 않아 소재와 허용 무게로 고르는 편이 낫습니다.</p>'
         '<p>스크럽마미 3종(18,900원)은 스크럽대디 스펀지 대디 4종(7,830원)으로 바꿀 수 있습니다. '
         '라비킷 캡슐표백제(18,900원)는 세제가 아니라 표백제라서, 일반 세탁세제와 값을 나란히 비교하지 않았습니다. '
         '표백을 더 싸게 하려면 과탄산소다를 계량해 쓰는 방법이 있습니다.</p>'
         '<p>아이템 전체의 대체템 차액은 <a href="../guides/value-alternatives.html">고가템 vs 대체템 비교표</a>에 모았습니다.</p>'),
        ("주의", "유튜브 아이템을 볼 때 주의할 점",
         '<p>최화정 유튜브는 TV 예능이 아니라 유튜브 채널이라 방송 회차 대신 영상이 공개된 시점을 적었습니다. 같은 제품이라도 영상에서 소개된 구성과 지금 판매되는 구성이 다를 수 있습니다.</p>'
         '<p>영상 설명란의 협찬·광고 표기와 판매처의 상품 구성을 함께 확인하고, 가격은 이 페이지의 확인 날짜를 기준으로 읽어 주세요.</p>'),
    ]
    faq = [
        {"q": "최화정 유튜브 아이템은 방송 회차가 왜 없나요?",
         "a": "TV 예능이 아니라 유튜브 채널이라 회차 대신 영상이 공개된 시점('쿠팡 인생템' 편 2025년 6월, '2026 하반기 잘산템' 편)을 적었습니다."},
        {"q": "세 제품 모두 최화정이 직접 산 제품인가요?",
         "a": "이 사이트는 영상에서 소개된 제품을 정리한 것입니다. 협찬·광고 여부는 제품별로 다를 수 있으니 영상 설명란 표기를 확인하세요."},
        {"q": "18,900원짜리 두 제품은 무엇이 다른가요?",
         "a": "스크럽마미는 꽃 모양 설거지 수세미 3종, 라비킷은 캡슐형 표백제입니다. 가격이 같아도 쓰임이 다릅니다."},
        {"q": "힙시트는 몇 개월부터 쓸 수 있나요?",
         "a": "피에고 순면 힙시트는 허용 무게 최대 20kg으로 안내됩니다. 아이가 목을 가누는 시기 이후부터 쓰는 것이 일반적이며, 판매처의 사용 연령 표기를 함께 확인하세요."},
    ]
    badges = (f'<span class="badge">모음</span><span class="badge badge-soft">최화정 유튜브</span>'
              f'<span class="badge badge-soft">아이템 {n}개</span>')
    return render_guide(
        slug="choihwajung-youtube", data=data,
        title="최화정 유튜브 추천 생활·주방템 총정리",
        description=f"최화정 유튜브 ‘쿠팡 인생템’·‘잘산템’ 편에 나온 생활·주방템 {n}개의 가격과 대체템을 표로 정리했습니다.",
        h1=f"최화정 유튜브에 나온 생활·주방템 {n}개",
        badges=badges,
        lede=f"힙시트부터 수세미, 캡슐 표백제까지. {names} 유튜브에 나온 생활·주방 아이템 {n}개를 정리했습니다.",
        intro=f"가격대는 {price_range(items)}이고, 세 제품 모두 5만 원을 넘지 않습니다.",
        lead_q="최화정 유튜브에 나온 아이템은 무엇이 있나?",
        lead_answer=f"{n}개입니다. {category_phrase(items)}이고, 모두 {names}이 소개한 제품입니다.",
        toc=[("요약", "한 줄 요약"), ("표", "아이템 표"), ("아이템", "아이템별 정리"),
             ("기준", "고르는 기준"), ("대체템", "대체템"), ("주의", "주의할 점"), ("faq", "자주 묻는 질문")],
        sections=sections, faq=faq, items=items)


def render_guide_value(data: dict) -> str:
    site = data["site"]
    items = sorted(data["items"], key=lambda it: it["price_value"], reverse=True)
    by_slug = {it["slug"]: it for it in data["items"]}
    total = len(items)
    n_pairs = len(VALUE_PAIRS)
    n_half = sum(1 for p in VALUE_PAIRS if p["alt_price"] * 2 <= by_slug[p["high"]]["price_value"])
    ordered = sorted(VALUE_PAIRS, key=lambda p: by_slug[p["high"]]["price_value"] - p["alt_price"], reverse=True)
    big = ordered[0]
    big_high = by_slug[big["high"]]
    big_diff = big_high["price_value"] - big["alt_price"]
    pair_by_slug = {p["high"]: p for p in VALUE_PAIRS}

    pair_rows = []
    for p in ordered:
        high = by_slug[p["high"]]
        diff = high["price_value"] - p["alt_price"]
        pct = round(diff / high["price_value"] * 100)
        alt = e(p["alt"])
        if p.get("alt_slug"):
            alt = f'<a href="../items/{p["alt_slug"]}.html">{alt}</a>'
        pair_rows.append([
            f'<a href="../items/{high["slug"]}.html">{e(high["card_name"])}</a>'
            + f'<br><span class="meta">{e(high["price"])}'
            + (" · 품절</span>" if high["availability"] == "SoldOut" else "</span>"),
            f'{alt}<br><span class="meta">{won(p["alt_price"])}</span>',
            f'<span class="nowrap">{won(diff)}</span><br><span class="meta nowrap">약 {pct}% 낮음</span>',
            f'<strong>대체</strong> {e(p["keeps"])}<br><strong>포기</strong> {e(p["loses"])}',
        ])

    rank_rows = []
    for i, it in enumerate(items, start=1):
        p = pair_by_slug.get(it["slug"])
        if p:
            alt = e(p["alt"]) + " " + won(p["alt_price"])
            if p.get("alt_slug"):
                alt = f'<a href="../items/{p["alt_slug"]}.html">{e(p["alt"])}</a> ' + won(p["alt_price"])
        else:
            alt = e(VALUE_NO_ALT.get(it["slug"], "확인된 대체템 없음"))
        price = e(it["price"]) + (' <span class="meta">품절</span>' if it["availability"] == "SoldOut" else "")
        rank_rows.append([str(i), f'<a href="../items/{it["slug"]}.html">{e(it["card_name"])}</a>',
                          e(it["program"]), e(it["category"]), price, alt])

    sections = [
        ("비교", "고가템과 대체템, 얼마나 차이 나나",
         f'<p>아래 표는 더 싼 대체템이 확인된 {n_pairs}개 아이템을 차액이 큰 순서로 정리한 것입니다. '
         f'가격은 {e(site["price_checked"])} 판매 페이지 기준이고, 대체템 가격은 같은 시점에 확인한 최저가입니다.</p>'
         + grid_table(f"방송에 나온 고가템 {n_pairs}개와 대체템의 가격 차이입니다.",
                      ["방송 아이템", "대체템", "차액", "대체되는 것 / 포기하는 것"],
                      pair_rows)),
        ("포기", "대체템으로 바꾸면 무엇을 포기하나",
         '<p>가격만 보고 바꾸면 실망할 수 있습니다. 아래는 대체템이 원제품의 어떤 기능을 채우지 못하는지 정리한 것입니다.</p>'
         '<ul class="tight">'
         '<li><strong>자동 뒤집기(롤팬):</strong> 대체템은 사각팬이라 고기를 직접 뒤집어야 합니다. 기름 튐을 줄이는 유리뚜껑도 롤팬 구성입니다.</li>'
         '<li><strong>저압 조리(알텐바흐):</strong> 스테인리스 냄비는 압력이 걸리지 않아 김치찜·갈비찜처럼 오래 끓이는 요리에서 시간이 더 걸립니다.</li>'
         '<li><strong>방짜유기 소재(놋향):</strong> 유기 특유의 색과 열전도는 스테인리스로 대체되지 않습니다. 대신 식기세척기 사용과 관리 부담이 사라집니다.</li>'
         '<li><strong>유리 용기(닌자):</strong> 조리 과정을 보면서 익히고 용기째 냉장 보관하는 방식은 바스켓형에서 안 됩니다.</li>'
         '<li><strong>저당 취사(쿠쿠):</strong> 같은 6인용이라도 저당 트레이와 제어 구조가 빠지면 당질 저감 효과는 없습니다.</li>'
         '</ul>'),
        ("계산", "차액은 어떻게 계산했나",
         '<p>두 제품의 확인 가격을 그대로 뺀 값입니다. 배송비, 쿠폰, 카드 할인, 사은품은 넣지 않았습니다. 판매처가 다르면 같은 제품도 가격이 다르므로, 표의 가격은 대표 판매처 한 곳의 확인가로 읽어 주세요.</p>'
         '<p>대체템 가격은 가장 작은 구성이나 최저가 상품을 기준으로 한 경우가 있습니다. 같은 이름이라도 용량·구성이 큰 제품으로 고르면 차액은 줄어들고, 반대로 원제품의 상위 모델과 비교하면 차이는 더 커집니다.</p>'
         '<p>놋향 방짜유기 전골판과 다이소 캣아이 선글라스는 확인 시점 품절이었습니다. 지금은 표의 가격으로 살 수 없고, 재입고 시 가격이 달라질 수 있습니다.</p>'),
        ("순위", "아이템 가격 순위와 대체템 유무",
         f'<p>아래 표는 아이템 {total}개를 확인 가격이 높은 순서로 세운 것입니다. 대체템 칸에 \'없음\'으로 적힌 제품은 더 싼 대체 제품이 확인되지 않았거나, 이미 최저가인 경우입니다.</p>'
         + grid_table(f"아이템 {total}개의 확인 가격 순위와 대체템 유무입니다.",
                      ["순위", "아이템", "프로그램", "카테고리", "확인 가격", "대체템"], rank_rows)),
        ("고가", "그래도 고가템을 사는 경우",
         '<p>놋향 전골판은 상차림과 선물, 쿠쿠 저당 밥솥은 매일 저당밥을 먹는 집, 닌자는 유리 용기로 조리 과정을 보는 경험, 르크루제는 색과 브랜드를 값으로 인정하는 경우에 맞습니다.</p>'
         '<p>대체템은 같은 장면을 더 싸게 만드는 선택지일 뿐입니다. 소재·기능·브랜드 자체가 목적이라면 원제품이 답이고, 이 표는 그 차액이 얼마인지 보여 주는 용도로 쓰면 됩니다.</p>'),
    ]
    faq = [
        {"q": "대체템은 같은 제품인가요?",
         "a": "아니요. 같은 장면을 더 낮은 예산으로 만드는 다른 제품입니다. 기능과 소재가 다르므로 표의 '포기하는 것'을 함께 보고 판단하세요."},
        {"q": "가장 차이가 큰 조합은 무엇인가요?",
         f"a": f"{big_high['card_name']}({big_high['price']})와 {big['alt']}({won(big['alt_price'])})으로 {won(big_diff)} 차이입니다."},
        {"q": "차액에 배송비도 포함되나요?",
         "a": "포함되지 않았습니다. 표의 가격은 판매처 표시가 기준이라 배송비·쿠폰·카드 할인에 따라 실제 결제액은 달라집니다."},
        {"q": "대체템이 없는 아이템은 무엇인가요?",
         "a": "코베아 엑스온 버너는 확인된 더 싼 대체템이 없고, 캅카 마인드팝과 코멧 양은냄비는 이미 2만 원 이하입니다. 다이소 캣아이 선글라스는 2,000원에 품절 상태이고, 라비킷 캡슐표백제는 세탁세제와 용도가 달라 대체템으로 묶지 않았습니다."},
    ]
    badges = ('<span class="badge">모음</span><span class="badge badge-soft">가격 비교</span>'
              f'<span class="badge badge-soft">아이템 {total}개</span>')
    return render_guide(
        slug="value-alternatives", data=data,
        title="방송 고가 주방·가전템 vs 반값 대체템 비교",
        description=f"방송에 나온 {total}개 아이템을 더 싼 대체템과 비교했습니다. {n_pairs}개는 대체가 가능하고 {n_half}개는 절반 이하 가격입니다.",
        h1="방송 고가템 vs 반값 대체템, 얼마나 차이 나나",
        badges=badges,
        lede="방송에 나온 제품을 그대로 사는 값과, 같은 장면을 더 싸게 만드는 값을 나란히 놓고 비교했습니다.",
        intro=f"대체템이 확인된 {n_pairs}개는 아래 비교표에, 나머지는 가격 순위표에 \'대체템 없음\'으로 표시했습니다.",
        lead_q="방송에 나온 고가템, 얼마까지 줄일 수 있나?",
        lead_answer=(f"{total}개 아이템 가운데 {n_pairs}개는 더 싼 대체 제품이 확인됐고, 그중 {n_half}개는 절반 이하 가격으로 바꿀 수 있습니다. "
                     f"차액이 가장 큰 것은 {big_high['card_name']}({big_high['price']})과 {big['alt']}({won(big['alt_price'])})으로 {won(big_diff)} 차이입니다."),
        toc=[("요약", "한 줄 요약"), ("비교", "가격 비교표"), ("포기", "포기하는 것"),
             ("계산", "계산 기준"), ("순위", "가격 순위"), ("고가", "고가템을 사는 경우"), ("faq", "자주 묻는 질문")],
        sections=sections, faq=faq, items=items)


def build_guide_pages(data: dict) -> dict[str, str]:
    return {
        "index.html": render_guide_hub(data),
        "nahonsan.html": render_guide_nahonsan(data),
        "jeonchamsi.html": render_guide_jeonchamsi(data),
        "choihwajung-youtube.html": render_guide_choihwajung(data),
        "value-alternatives.html": render_guide_value(data),
    }


def validate_guides(pages: dict[str, str]) -> list[str]:
    problems: list[str] = []
    titles: dict[str, str] = {}
    for name, raw in pages.items():
        title = re.search(r"<title>(.*?)</title>", raw, re.S).group(1)
        desc = re.search(r'name="description" content="(.*?)"', raw, re.S).group(1)
        if len(title) > 40:
            problems.append(f"guides/{name}: title {len(title)}자 (40자 초과)")
        if len(desc) > 80:
            problems.append(f"guides/{name}: description {len(desc)}자 (80자 초과)")
        if title in titles:
            problems.append(f"guides/{name}: title 중복 ({title})")
        titles[title] = name
        if "<table>" not in raw:
            problems.append(f"guides/{name}: 표 없음")
    return problems


# --------------------------------------------------------------------------
# trust pages
# --------------------------------------------------------------------------
def render_about(data: dict) -> str:
    site = data["site"]
    canonical = site["base_url"] + "/about.html"
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
{head_block(title="사이트 소개 | 방송집템", description="방송집템이 방송에 나온 제품을 확인하고 정리하는 방식, 광고와 제휴 운영 원칙을 안내합니다.",
            canonical=canonical, prefix="", og_image=f'{site["base_url"]}/assets/og-cover.png')}
</head>
<body>
<a class="skip" href="#main">본문으로 바로가기</a>
{header_html("", "about")}
<main id="main" class="wrap page prose">
  <h1>사이트 소개</h1>
  <p class="lede">방송집템은 TV 예능과 유튜브에 나온 생활·주방·가전·캠핑 제품이 무엇인지, 얼마인지, 더 싼 대안은 무엇인지 정리하는 사이트입니다.</p>

  <h2>무엇을 정리하나요?</h2>
  <p>방송을 보다가 "저 냄비 어디 거지?" 하고 검색해 본 경험에서 시작했습니다. 검색하면 비슷하게 생긴 다른 제품이 먼저 나오고, 가격은 방송 직후와 지금이 다릅니다. 그래서 이 사이트는 <strong>방송 회차·브랜드·모델명·확인 날짜</strong>를 함께 적고, 표로 비교합니다.</p>

  <h2>어떻게 확인하나요?</h2>
  <ul class="tight">
    <li>방송 날짜와 회차를 확인하고, 그 장면에 나온 제품을 방송 직후 정리된 여러 자료에서 교차 확인합니다.</li>
    <li>브랜드 공식몰과 판매처의 모델명·구성·크기·소재를 대조합니다.</li>
    <li>가격은 확인한 날짜와 함께 적고, 정가와 할인가를 구분해 표기합니다.</li>
    <li>방송 화면만으로 브랜드를 단정하기 어려우면 그 사실을 글에 적습니다.</li>
  </ul>
  <p>이 사이트는 제품을 직접 사서 써 본 후기가 아니라, 방송 회차와 공개된 방송 정리 자료, 브랜드·판매처의 판매 페이지를 대조해 정리합니다. 그래서 표와 글에는 항상 확인 날짜와 출처를 함께 적습니다.</p>

  <h2>광고와 제휴</h2>
  <p>이 사이트는 쿠팡 파트너스 등 제휴 링크로 운영되며, Google AdSense 광고는 게재가 승인되면 함께 표시됩니다. 제휴 링크를 통해 구매해도 소비자가 내는 금액은 달라지지 않으며, 사이트가 판매처로부터 일정액의 수수료를 받습니다. 제휴 여부와 관계없이 확인된 정보를 같은 기준으로 적습니다.</p>

  <h2>정보의 한계</h2>
  <p>가격과 재고는 확인 시점({e(site["price_checked"])})의 판매 페이지 기준이며 이후 바뀔 수 있습니다. 제품 사양은 제조사·판매처 표기를 인용한 것이므로, 구매 전 최종 확인은 판매 페이지에서 해 주세요. 방송 화면 캡처는 사용하지 않으며, 제품 사진은 각 브랜드 공식몰과 공식 판매처가 공개한 제품 이미지를 ‘어떤 제품인지’ 보여 주는 목적으로만 씁니다. 이미지의 권리는 각 브랜드에 있고, 권리자의 요청이 있으면 해당 이미지를 바로 내립니다.</p>

  <h2>문의</h2>
  <p>제품 정보 정정, 방송 제보, 제휴 문의는 <a href="contact.html">문의하기</a> 페이지의 문의 폼으로 보내 주세요. 폼 대신 메일이 편하면 <a href="mailto:{e(site["contact_email"])}">{e(site["contact_email"])}</a>으로 보내 주시면 됩니다. 확인 후 2~3일 안에 답변드립니다.</p>

  <p class="backlink"><a href="/">← 전체 아이템 보기</a></p>
</main>
{footer_html("", site)}
</body>
</html>
"""


def render_privacy(data: dict) -> str:
    site = data["site"]
    canonical = site["base_url"] + "/privacy.html"
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
{head_block(title="개인정보처리방침 | 방송집템", description="방송집템의 개인정보 처리 방침, 쿠키와 제3자 광고(Google AdSense) 고지, 제휴 링크 안내.",
            canonical=canonical, prefix="", og_image=f'{site["base_url"]}/assets/og-cover.png')}
</head>
<body>
<a class="skip" href="#main">본문으로 바로가기</a>
{header_html("", "")}
<main id="main" class="wrap page prose">
  <h1>개인정보처리방침</h1>
  <p class="lede">시행일: {e(BUILD_STAMP)} · 방송집템({e(site["domain"])})은 이용자의 개인정보를 최소한으로 처리합니다.</p>

  <h2>1. 수집하는 개인정보</h2>
  <p>이 사이트는 회원가입 기능이 없으며, 이름·전화번호·주민등록번호 같은 개인정보를 직접 수집하지 않습니다. 문의·정정 요청 폼(Google Forms)을 제출하면 작성한 내용과 선택 입력한 연락처가 수집되며, 이는 답변 목적으로만 사용하고 답변이 끝나면 파기합니다. 폼 응답에는 Google의 개인정보처리방침이 함께 적용됩니다.</p>

  <h2>2. 쿠키와 제3자 광고</h2>
  <p>이 사이트는 쿠팡 파트너스 등 제휴 링크로 운영되며, Google AdSense 등 제3자 광고를 게재할 수 있습니다. 광고를 게재할 경우 Google을 포함한 제3자 광고 사업자는 쿠키를 사용해 이용자가 이 사이트나 다른 사이트를 방문한 기록을 바탕으로 광고를 게재할 수 있습니다. Google의 광고 쿠키 사용으로 Google과 파트너가 이용자에게 적합한 광고를 제공합니다. 이용자는 <a href="https://www.google.com/settings/ads" rel="nofollow noopener" target="_blank">Google 광고 설정</a>에서 맞춤 광고를 해제할 수 있고, <a href="https://www.aboutads.info" rel="nofollow noopener" target="_blank">www.aboutads.info</a>에서 제3자 광고 사업자의 쿠키 사용을 거부할 수 있습니다. 방문 통계는 Google Analytics 4로 수집하며 이때에도 쿠키가 사용됩니다. 브라우저에서 쿠키를 차단하면 통계 수집이 제한됩니다.</p>

  <h2>3. 제휴 링크</h2>
  <p>이 사이트의 구매 링크에는 쿠팡 파트너스 등 제휴 링크가 포함됩니다. 링크를 통해 구매하면 사이트가 판매처로부터 일정액의 수수료를 받으며, 이용자가 지불하는 금액은 달라지지 않습니다. 외부 판매처의 개인정보 처리에는 해당 사이트의 방침이 적용됩니다.</p>

  <h2>4. 접속 기록</h2>
  <p>사이트 운영 서버 또는 호스팅 사업자가 접속 로그, 브라우저 정보, 접속 시간을 자동으로 기록할 수 있습니다. 이 정보는 통계와 보안 목적으로만 사용합니다.</p>

  <h2>5. 이용자의 권리</h2>
  <p>이용자는 자신의 개인정보 열람·정정·삭제를 요청할 수 있습니다. 아래 문의처의 문의 폼이나 메일(<a href="mailto:{e(site["contact_email"])}">{e(site["contact_email"])}</a>)로 요청하면 지체 없이 처리합니다.</p>

  <h2>6. 문의처</h2>
  <p>개인정보 관련 문의: <a href="{e(site["contact_form_url"])}" rel="noopener" target="_blank">문의·정정 요청 폼</a>(Google Forms) · 메일 <a href="mailto:{e(site["contact_email"])}">{e(site["contact_email"])}</a></p>

  <h2>7. 방침 변경</h2>
  <p>이 방침이 바뀌면 이 페이지에 변경 날짜와 내용을 게시합니다.</p>

  <p class="backlink"><a href="/">← 전체 아이템 보기</a></p>
</main>
{footer_html("", site)}
</body>
</html>
"""


def render_contact(data: dict) -> str:
    site = data["site"]
    canonical = site["base_url"] + "/contact.html"
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
{head_block(title="문의하기 | 방송집템", description="방송집템에 제품 정보 정정, 방송 제보, 제휴 문의를 보내는 방법을 안내합니다.",
            canonical=canonical, prefix="", og_image=f'{site["base_url"]}/assets/og-cover.png')}
</head>
<body>
<a class="skip" href="#main">본문으로 바로가기</a>
{header_html("", "contact")}
<main id="main" class="wrap page prose">
  <h1>문의하기</h1>
  <p class="lede">제품 정보 정정, 방송 제보, 제휴 문의는 아래 문의 폼으로 보내 주세요. 확인 후 2~3일 안에 답변드립니다.</p>

  <h2>문의·정정 요청 폼</h2>
  <p><a class="btn btn-primary" href="{e(site["contact_form_url"])}" rel="noopener" target="_blank">문의·정정 요청 폼 열기 →</a></p>
  <p class="meta">Google Forms로 접수됩니다. 구글 로그인 없이 보낼 수 있고, 답변은 남겨 주신 연락처나 폼 응답으로 드립니다. 접수 내용은 운영자만 확인합니다.</p>

  <h2>메일로 문의하기</h2>
  <p>폼 작성이 어렵거나 파일을 함께 보내야 하면 <a href="mailto:{e(site["contact_email"])}">{e(site["contact_email"])}</a>으로 보내 주세요. 제목에 [정정]·[제보]·[제휴] 가운데 하나를 적어 주시면 확인이 빠릅니다. 확인 후 2~3일 안에 답변드립니다.</p>

  <h2>이런 내용을 보내 주세요</h2>
  <ul class="tight">
    <li><strong>정보 정정:</strong> 페이지 주소와 틀린 부분, 근거가 되는 판매처나 공식 자료 링크</li>
    <li><strong>방송 제보:</strong> 프로그램명, 방송 날짜(회차), 장면 설명, 제품이 보이는 시점</li>
    <li><strong>제휴·광고:</strong> 회사명, 제안 내용, 담당자 연락처</li>
    <li><strong>권리 관련:</strong> 저작권·초상권 문제가 있다고 판단되는 페이지 주소와 사유</li>
  </ul>

  <h2>답변하지 못하는 경우</h2>
  <p>제품 구매·배송·환불 문의는 판매처(쿠팡 등) 고객센터로 문의해 주세요. 이 사이트는 판매자가 아니며, 주문을 대신 처리하지 않습니다.</p>

  <h2>자주 받는 질문</h2>
  <h3>가격이 글과 다르게 표시되는데 정정해 주실 수 있나요?</h3>
  <p>네. 페이지 주소와 함께 판매처에서 본 가격, 확인한 날짜를 적어 보내 주시면 확인 후 표를 수정합니다. 가격은 확인 날짜를 함께 적기 때문에, 날짜가 다르면 두 값이 모두 사실일 수 있습니다.</p>

  <h3>방송에 나온 제품인데 사이트에 없습니다.</h3>
  <p>프로그램명과 방송 날짜(회차), 제품이 보이는 장면을 알려 주세요. 브랜드와 모델명을 확인할 수 있으면 새 글로 정리합니다.</p>

  <h3>제품 협찬이나 광고를 받으시나요?</h3>
  <p>제휴 링크와 광고로 운영되며, 협찬 여부와 관계없이 확인된 정보를 같은 기준으로 적습니다. 협찬을 받은 글이 생기면 그 사실을 글 상단에 표시합니다.</p>

  <p class="backlink"><a href="/">← 전체 아이템 보기</a></p>
</main>
{footer_html("", site)}
</body>
</html>
"""


def render_terms(data: dict) -> str:
    site = data["site"]
    canonical = site["base_url"] + "/terms.html"
    summary = table_html({
        "caption": "방송집템 서비스의 성격과 이용 조건을 한 표로 요약했습니다.",
        "head": ["구분", "내용"],
        "rows": [
            ["서비스", "TV·유튜브에 나온 생활·주방·가전·캠핑 제품의 브랜드·가격·대체 제품 정보를 표로 정리해 제공"],
            ["이용 요금", "무료(회원가입 없음)"],
            ["정보 기준일", f'{site["price_checked"]} 판매 페이지 기준, 이후 가격·재고 변동 가능'],
            ["광고·제휴", "Google AdSense 광고(승인 후 게재), 쿠팡 파트너스 등 제휴 링크 포함"],
            ["문의·정정", "문의·정정 요청 폼(Google Forms) 또는 메일로 접수"],
        ],
    })
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
{head_block(title="이용약관 | 방송집템", description="방송집템 이용약관: 정보 제공 범위와 한계, 제휴·광고 고지, 저작권·이미지 삭제 요청, 이용자 의무를 안내합니다.",
            canonical=canonical, prefix="", og_image=f'{site["base_url"]}/assets/og-cover.png')}
</head>
<body>
<a class="skip" href="#main">본문으로 바로가기</a>
{header_html("", "")}
<main id="main" class="wrap page prose">
  <h1>이용약관</h1>
  <p class="lede">시행일: {e(BUILD_STAMP)} · 이 약관은 방송집템({e(site["domain"])})을 이용할 때 적용되는 조건을 정한 것입니다.</p>

  <h2>1. 목적</h2>
  <p>이 약관은 방송집템(이하 “사이트”)이 제공하는 정보 서비스의 이용 조건과 절차, 사이트와 이용자의 권리·의무를 정하는 데 목적이 있습니다. 사이트에 접속하거나 글을 읽는 것만으로 이 약관에 동의한 것으로 봅니다.</p>

  <h2>2. 서비스의 내용</h2>
  <p>사이트는 방송과 유튜브에 나온 제품을 정리한 정보 페이지를 무료로 제공합니다. 회원가입이나 로그인은 없으며, 어떤 글도 구매를 강제하지 않습니다.</p>
  {summary}

  <h2>3. 정보의 성격과 한계</h2>
  <p>사이트의 가격·재고·스펙은 작성 시점에 공개된 판매 페이지와 브랜드 자료를 대조해 적은 값입니다. 확인 날짜를 함께 적고 있으나 상품 가격과 재고는 판매처 사정으로 언제든 바뀝니다. 따라서 사이트의 정보는 구매 판단의 참고 자료이며, 최종 가격·구성·배송 조건은 구매 전 판매처 페이지에서 확인해야 합니다. 방송 화면만으로 브랜드를 단정하기 어려운 경우에는 그 한계를 글에 함께 적습니다.</p>

  <h2>4. 제휴 링크와 광고</h2>
  <p>사이트는 쿠팡 파트너스 등 제휴 마케팅으로 운영되며, Google AdSense 광고는 게재가 승인되면 함께 표시됩니다. 글 안의 구매 링크 가운데 일부는 제휴 링크이며, 이용자가 그 링크를 통해 구매하면 사이트가 판매처로부터 일정액의 수수료를 받습니다. 이때 이용자가 실제로 지불하는 금액은 달라지지 않습니다. 제휴 여부와 관계없이 확인된 정보를 같은 기준으로 적고, 대가를 받고 쓴 글에는 그 사실을 글에 표시합니다.</p>

  <h2>5. 지식재산권과 제품 이미지</h2>
  <p>사이트가 직접 작성한 글과 표의 저작권은 사이트 운영자에게 있습니다. 제품 사진은 각 브랜드와 공식 판매처가 공개한 이미지를 ‘어떤 제품인지’ 보여 주는 목적으로만 사용하며, 이미지의 권리는 각 권리자에게 있습니다. 권리자가 게시 중단을 요청하면 확인 후 해당 이미지나 내용을 지체 없이 내립니다. 요청은 <a href="{e(site["contact_form_url"])}" rel="noopener" target="_blank">문의·정정 요청 폼</a>으로 페이지 주소와 사유를 적어 보내 주세요.</p>

  <h2>6. 이용자의 의무</h2>
  <ul class="tight">
    <li>사이트의 글과 표를 인용할 때는 출처(페이지 주소)를 밝혀 주세요.</li>
    <li>검색엔진의 색인을 위한 크롤링은 허용되지만, 대량으로 긁어 모아 다른 사이트나 서비스에 그대로 옮기는 행위는 금지합니다.</li>
    <li>사이트의 정보를 근거로 판매처·브랜드에 허위 사실을 주장하거나 분쟁을 일으키는 행위는 금지합니다.</li>
  </ul>

  <h2>7. 외부 링크와 판매자의 책임</h2>
  <p>사이트는 판매자가 아닙니다. 제품의 주문·결제·배송·교환·환불은 링크된 판매처(쿠팡, 브랜드 공식몰 등)가 처리하며, 그 과정의 책임은 해당 판매처와 거래 당사자에게 있습니다. 외부 링크로 이동한 뒤의 개인정보 처리에는 그 사이트의 방침이 적용됩니다.</p>

  <h2>8. 개인정보</h2>
  <p>사이트가 처리하는 개인정보의 범위와 목적은 <a href="privacy.html">개인정보처리방침</a>에 따릅니다. 문의·정정 요청 폼으로 보낸 내용은 답변 목적으로만 사용합니다.</p>

  <h2>9. 면책</h2>
  <p>사이트는 확인된 자료를 성실히 정리하지만, 정보의 완전성·최신성을 보증하지 않습니다. 사이트의 정보를 참고해 내린 구매·투자 등 결정과 그 결과에 대한 책임은 이용자에게 있습니다. 다만 사이트의 고의나 중대한 과실로 손해가 생긴 경우에는 관련 법령에 따릅니다.</p>

  <h2>10. 약관의 변경</h2>
  <p>이 약관이 바뀌면 변경 내용과 시행 날짜를 이 페이지에 올립니다. 변경된 약관은 게시한 날부터 적용됩니다.</p>

  <h2>11. 문의처</h2>
  <p>약관·정보 정정·권리 관련 문의: <a href="{e(site["contact_form_url"])}" rel="noopener" target="_blank">문의·정정 요청 폼</a>(Google Forms) 또는 메일 <a href="mailto:{e(site["contact_email"])}">{e(site["contact_email"])}</a>. 확인 후 2~3일 안에 답변합니다.</p>

  <p class="backlink"><a href="/">← 전체 아이템 보기</a> · <a href="about.html">사이트 소개</a> · <a href="privacy.html">개인정보처리방침</a> · <a href="contact.html">문의하기</a></p>
</main>
{footer_html("", site)}
</body>
</html>
"""


# --------------------------------------------------------------------------
# robots / sitemap / rss / og image
# --------------------------------------------------------------------------
def render_robots(site: dict) -> str:
    base = site["base_url"]
    return f"""# robots.txt for {site['domain']}
User-agent: *
Allow: /
Disallow: /assets/drafts/

# 네이버 검색
User-agent: Yeti
Allow: /

# Google 검색
User-agent: Googlebot
Allow: /

User-agent: Googlebot-Image
Allow: /

# AI 검색·답변 엔진
User-agent: GPTBot
Allow: /

User-agent: OAI-SearchBot
Allow: /

User-agent: ChatGPT-User
Allow: /

User-agent: PerplexityBot
Allow: /

User-agent: ClaudeBot
Allow: /

User-agent: Claude-Web
Allow: /

User-agent: Google-Extended
Allow: /

Sitemap: {base}/sitemap.xml
"""


def render_sitemap(data: dict) -> str:
    site = data["site"]
    urls = [
        (site["base_url"] + "/", "1.0", "daily"),
        (site["base_url"] + "/guides/", "0.8", "weekly"),
        (site["base_url"] + "/guides/nahonsan.html", "0.8", "weekly"),
        (site["base_url"] + "/guides/jeonchamsi.html", "0.8", "weekly"),
        (site["base_url"] + "/guides/choihwajung-youtube.html", "0.8", "weekly"),
        (site["base_url"] + "/guides/value-alternatives.html", "0.8", "weekly"),
        (site["base_url"] + "/about.html", "0.5", "monthly"),
        (site["base_url"] + "/privacy.html", "0.3", "yearly"),
        (site["base_url"] + "/terms.html", "0.3", "yearly"),
        (site["base_url"] + "/contact.html", "0.3", "yearly"),
    ]
    urls += [(f'{site["base_url"]}/items/{it["slug"]}.html', "0.9", "weekly") for it in data["items"]]
    body = "".join(
        f"""
  <url>
    <loc>{e(u)}</loc>
    <lastmod>{BUILD_STAMP}</lastmod>
    <changefreq>{freq}</changefreq>
    <priority>{prio}</priority>
  </url>""" for u, prio, freq in urls)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">{body}
</urlset>
"""


def render_rss(data: dict) -> str:
    """네이버 서치어드바이저·구글에 제출하는 RSS 2.0 — 아이템과 가이드를 함께 담는다.

    아이템은 데이터에 추가된 순서의 역순(최근 추가분 먼저)으로 놓고, 그 뒤에 모음 페이지를 붙인다.
    """
    site = data["site"]
    now = datetime.now(KST).strftime("%a, %d %b %Y %H:%M:%S +0900")
    entries = []
    for it in reversed(data["items"]):
        url = f'{site["base_url"]}/items/{it["slug"]}.html'
        entries.append(f"""  <item>
    <title>{e(it["title"])}</title>
    <link>{e(url)}</link>
    <guid isPermaLink="true">{e(url)}</guid>
    <description>{e(it["description"])}</description>
    <category>{e(it["category"])}</category>
    <pubDate>{now}</pubDate>
  </item>""")
    guide_titles = {
        "index.html": ("프로그램·비교 모음", "프로그램별 아이템 모음과 고가템·대체템 비교를 한 페이지에 정리했습니다."),
        "nahonsan.html": ("나 혼자 산다 주방·가전·캠핑템", "나 혼자 산다에 나온 아이템을 방송 회차·가격과 함께 모았습니다."),
        "jeonchamsi.html": ("전지적 참견 시점 생활·주방·가전템", "전지적 참견 시점에 나온 아이템을 가격·스펙과 함께 모았습니다."),
        "choihwajung-youtube.html": ("최화정 유튜브 생활·주방템", "최화정 유튜브에 나온 생활·주방 아이템을 정리했습니다."),
        "value-alternatives.html": ("고가템 vs 대체템 비교", "방송에 나온 고가템과 더 싼 대체템의 가격 차이를 표로 비교했습니다."),
    }
    for name, (title, desc) in guide_titles.items():
        path = "guides/" if name == "index.html" else f"guides/{name}"
        url = f'{site["base_url"]}/{path}'
        entries.append(f"""  <item>
    <title>{e(title)}</title>
    <link>{e(url)}</link>
    <guid isPermaLink="true">{e(url)}</guid>
    <description>{e(desc)}</description>
    <category>모음</category>
    <pubDate>{now}</pubDate>
  </item>""")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
  <title>{e(site["name"])} — {e(site["tagline"])}</title>
  <link>{e(site["base_url"])}/</link>
  <description>{e(site["description"])}</description>
  <language>ko-KR</language>
  <lastBuildDate>{now}</lastBuildDate>
  <atom:link href="{e(site["base_url"])}/rss.xml" rel="self" type="application/rss+xml"/>
{chr(10).join(entries)}
</channel>
</rss>
"""


def render_og_cover(data: dict) -> None:
    """OG 이미지를 만든다. PIL이 없으면 건너뛴다."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return

    fonts = [
        "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf",
        "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.otf",
    ]
    font_path = next((f for f in fonts if Path(f).exists()), None)
    if not font_path:
        return

    W, H = 1200, 630
    img = Image.new("RGB", (W, H), "#faf6f0")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 12], fill="#c4553b")
    big = ImageFont.truetype(font_path, 92)
    mid = ImageFont.truetype(font_path, 42)
    small = ImageFont.truetype(font_path, 30)
    d.text((80, 150), "방송집템", font=big, fill="#241f1a")
    d.text((80, 290), "TV·유튜브에 나온", font=mid, fill="#5c5148")
    d.text((80, 350), "우리 집 생활·주방·가전템", font=mid, fill="#5c5148")
    d.text((80, 470), "브랜드 · 실제 가격 · 가성비 대체 제품", font=small, fill="#8a7d70")
    d.text((80, 540), "bangsongzip.kr", font=small, fill="#c4553b")
    d.rectangle([80, 240, 260, 248], fill="#5f7355")
    ASSETS.mkdir(parents=True, exist_ok=True)
    img.save(ASSETS / "og-cover.png", optimize=True)


# --------------------------------------------------------------------------
# validation + main
# --------------------------------------------------------------------------
def validate(data: dict) -> list[str]:
    problems = []
    slugs = set()
    for it in data["items"]:
        if it["slug"] in slugs:
            problems.append(f'중복 slug: {it["slug"]}')
        slugs.add(it["slug"])
        if len(it["title"]) > 40:
            problems.append(f'{it["slug"]}: title {len(it["title"])}자 (40자 초과)')
        if len(it["description"]) > 80:
            problems.append(f'{it["slug"]}: description {len(it["description"])}자 (80자 초과)')
        if not it.get("sections"):
            problems.append(f'{it["slug"]}: 섹션 없음')
        if not any(s.get("table") for s in it["sections"]):
            problems.append(f'{it["slug"]}: 표 없음')
        if not it.get("faq"):
            problems.append(f'{it["slug"]}: FAQ 없음')
        for sec in it["sections"]:
            if not sec.get("answer"):
                problems.append(f'{it["slug"]}: "{sec["h2"]}" 직답 없음')
        for link in it["links"]:
            if not re.match(r"^https://", link["url"]):
                problems.append(f'{it["slug"]}: 링크가 https가 아님 {link["url"]}')
    return problems


def main() -> None:
    data = load_data()
    problems = validate(data)
    if problems:
        print("검증 경고:")
        for p in problems:
            print("  -", p)

    site = data["site"]
    ITEMS_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    GUIDES_DIR.mkdir(parents=True, exist_ok=True)

    (ROOT / "index.html").write_text(render_index(data), encoding="utf-8")
    for it in data["items"]:
        (ITEMS_DIR / f'{it["slug"]}.html').write_text(render_item(it, data), encoding="utf-8")
    guide_pages = build_guide_pages(data)
    for name, raw in guide_pages.items():
        (GUIDES_DIR / name).write_text(raw, encoding="utf-8")
    guide_problems = validate_guides(guide_pages)
    if guide_problems:
        print("검증 경고:")
        for p in guide_problems:
            print("  -", p)
    (ROOT / "about.html").write_text(render_about(data), encoding="utf-8")
    (ROOT / "privacy.html").write_text(render_privacy(data), encoding="utf-8")
    (ROOT / "terms.html").write_text(render_terms(data), encoding="utf-8")
    (ROOT / "contact.html").write_text(render_contact(data), encoding="utf-8")
    (ROOT / "robots.txt").write_text(render_robots(site), encoding="utf-8")
    (ROOT / "sitemap.xml").write_text(render_sitemap(data), encoding="utf-8")
    (ROOT / "rss.xml").write_text(render_rss(data), encoding="utf-8")
    render_og_cover(data)

    pages = 5 + len(data["items"]) + len(guide_pages)
    print(f"빌드 완료 · 페이지 {pages}개 + sitemap/rss/robots · 아이템 {len(data['items'])}개 · 모음 {len(guide_pages)}개")


if __name__ == "__main__":
    main()
