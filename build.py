#!/usr/bin/env python3
"""방송집템 (bangsongzip.kr) 정적 사이트 생성기.

data/items.json 하나만 고치고 `python3 build.py`를 실행하면
index.html, items/*.html, about/privacy/contact, sitemap.xml, rss.xml,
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
}

KST = timezone(timedelta(hours=9))
BUILD_STAMP = datetime.now(KST).strftime("%Y-%m-%d")

e = html.escape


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


def img_attrs(image: dict, *, cls: str = "", prefix: str = "") -> str:
    """<img> 공통 속성. 크기를 알면 width/height로 레이아웃 흔들림을 막는다."""
    parts = [f'src="{e(prefix + image["rel"])}"']
    if image.get("width") and image.get("height"):
        parts += [f'width="{image["width"]}"', f'height="{image["height"]}"']
    parts += ['loading="lazy"', 'decoding="async"']
    if cls:
        parts.insert(0, f'class="{cls}"')
    return " ".join(parts)


def rel(path: str, prefix: str = "") -> str:
    """사이트 루트 기준 경로를 현재 페이지 깊이에 맞춰 상대 경로로 바꾼다."""
    if path.startswith(("http://", "https://", "mailto:", "#")):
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
    rows = []
    for src in item.get("evidence", []):
        rows.append(
            f'<li><a href="{e(src["url"])}" rel="nofollow noopener" target="_blank">'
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
    def nav(href: str, label: str, key: str) -> str:
        cls = ' class="active"' if active == key else ""
        return f'<a href="{rel(href, prefix)}"{cls}>{label}</a>'

    return f"""<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="{rel("index.html", prefix)}">
      <span class="brand-mark" aria-hidden="true">집</span>
      <span class="brand-text">방송집템<small>방송에 나온 우리 집 아이템</small></span>
    </a>
    <nav class="site-nav" aria-label="주요 메뉴">
      {nav("index.html", "전체 아이템", "home")}
      {nav("index.html#콘텐츠-원칙", "검증 기준", "method")}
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
      <p class="footer-note">{e(site["tagline"])}<br>TV·유튜브에 나온 생활·주방·가전·캠핑템을 직접 확인한 정보로 정리합니다.</p>
    </div>
    <div>
      <p class="footer-head">안내</p>
      <ul>
        <li><a href="{rel("about.html", prefix)}">사이트 소개</a></li>
        <li><a href="{rel("privacy.html", prefix)}">개인정보처리방침</a></li>
        <li><a href="{rel("contact.html", prefix)}">문의하기</a></li>
        <li><a href="{rel("rss.xml", prefix)}">RSS</a></li>
      </ul>
    </div>
    <div>
      <p class="footer-head">고지</p>
      <p class="footer-note">이 사이트는 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받을 수 있습니다. 가격과 재고는 확인 시점({e(site["price_checked"])}) 기준이며 판매처 사정에 따라 달라집니다.</p>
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

    cta_primary = item["links"][0]
    cta_class = "btn btn-primary"
    cta_label = cta_primary["label"]

    image = item_image(item["slug"])
    image_alt = f'{item["card_name"]} 공식 제품 사진'
    og_image = f'{site["base_url"]}/{image["rel"]}' if image else f'{site["base_url"]}/assets/og-cover.png'
    og_w = image["width"] if image and image["width"] else 1200
    og_h = image["height"] if image and image["height"] else 630

    sections_html = []
    toc_items = []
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
        parts.append("</section>")
        sections_html.append("\n".join(parts))

    toc = '<nav class="toc" aria-labelledby="toc-title"><p id="toc-title">이 글에서 확인할 내용</p><ol>' + "".join(toc_items) + \
          '<li><a href="#faq">자주 묻는 질문</a></li><li><a href="#sources">정보를 확인한 자료</a></li></ol></nav>'

    related = "".join(
        f"""<a class="mini-card" href="{e(o["slug"])}.html">
              <span class="badge badge-soft">{e(o["program"])}</span>
              <strong>{e(o["card_name"])}</strong>
              <span class="mini-price">{e(o["price"])}</span>
            </a>""" for o in others)

    spec_rows = item["sections"][0]["table"]["rows"]
    additional_props = [{"@type": "PropertyValue", "name": r[0], "value": r[1]} for r in spec_rows]

    product_ld = {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": item["name"],
        "image": og_image,
        "brand": {"@type": "Brand", "name": item["brand"]},
        "model": item["model"],
        "description": item["description"],
        "category": item["category"],
        "additionalProperty": additional_props,
        "offers": {
            "@type": "Offer",
            "url": cta_primary["url"],
            "priceCurrency": "KRW",
            "price": item["price_value"],
            "availability": "https://schema.org/" + item["availability"],
            "priceValidUntil": "2027-06-30",
            "seller": {"@type": "Organization", "name": "쿠팡" if cta_primary["kind"] == "product" else "판매처"},
        },
    }
    article_ld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": item["title"],
        "description": item["description"],
        "datePublished": BUILD_STAMP,
        "dateModified": BUILD_STAMP,
        "inLanguage": "ko-KR",
        "author": {"@type": "Organization", "name": site["author"]},
        "publisher": {"@type": "Organization", "name": site["name"], "url": site["base_url"]},
        "mainEntityOfPage": {"@type": "WebPage", "@id": canonical},
        "about": {"@type": "Thing", "name": f'{item["program"]} {item["card_name"]}'},
        "isAccessibleForFree": True,
    }
    breadcrumb_ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "방송집템", "item": site["base_url"] + "/"},
            {"@type": "ListItem", "position": 2, "name": item["category"],
             "item": site["base_url"] + "/index.html"},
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
    extra_ld = "\n".join(jsonld_script(x) for x in (product_ld, article_ld, breadcrumb_ld, faq_ld))

    hero_media = ""
    if image:
        hero_media = f"""
        <figure class="item-hero-media{' is-cover' if image['fit'] == 'cover' else ''}{' focal-' + image['focal'] if image['focal'] != 'center' else ''}">
          <img {img_attrs(image, cls='item-hero-img', prefix=prefix)} alt="{e(image_alt)}">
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
    <a href="{prefix}index.html">전체 아이템</a>
    <span aria-hidden="true">›</span>
    <a href="{prefix}index.html#{e(item["category"])}">{e(item["category"])}</a>
    <span aria-hidden="true">›</span>
    <span aria-current="page">{e(item["card_name"])}</span>
  </nav>

  <article>
    <header class="item-head">
      <div class="item-hero">
        <div class="item-hero-copy">
          <div class="badges">
            <span class="badge">{e(item["program"])}</span>
            <span class="badge badge-soft">{e(item["category"])}</span>
            <span class="badge badge-soft">{e(item["episode"])}</span>
          </div>
          <h1>{e(item["h1"])}</h1>
          <p class="lede">{e(item["lede"])}</p>
        </div>{hero_media}
      </div>
      <div class="price-row">
        <div>
          <p class="price-label">확인된 판매가</p>
          <p class="price-big">{e(item["price"])}</p>
          <p class="price-note">{e(item["price_note"])}</p>
        </div>
        <a class="{cta_class}" href="{e(cta_primary["url"])}" rel="sponsored nofollow noopener" target="_blank">{e(cta_label)} →</a>
      </div>
    </header>

    <aside class="disclosure" role="note">
      <strong>제휴 고지</strong>
      <p>이 페이지의 구매 링크는 쿠팡 파트너스 등 제휴 활동의 일환으로, 구매가 이루어질 때 사이트가 일정액의 수수료를 제공받을 수 있습니다. 가격은 {e(site["price_checked"])} 확인 기준이며, 실제 결제 금액은 판매처에서 확인하세요.</p>
    </aside>

    <div class="ad-slot" aria-hidden="true"><span>광고 영역 (Google AdSense)</span></div>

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

    <div class="ad-slot" aria-hidden="true"><span>광고 영역 (Google AdSense)</span></div>

    <section class="related">
      <h2>이런 아이템도 확인해 보세요</h2>
      <div class="mini-grid">{related}</div>
    </section>
  </article>
</main>

{footer_html(prefix, site)}
</body>
</html>
"""


# --------------------------------------------------------------------------
# index page
# --------------------------------------------------------------------------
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
            <p class="card-summary">{e(it["card_summary"])}</p>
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
  <section class="hero">
    <div class="wrap hero-inner hero-grid">
      <div class="hero-copy">
      <p class="eyebrow">방송 보고 검색했던 그 물건</p>
      <h1>TV·유튜브에 나온<br>우리 집 생활·주방·가전템</h1>
      <p class="hero-sub">"저 냄비 어디 거지?" 싶었던 순간을 위해, 방송에 나온 제품의 브랜드·모델명·실제 가격과 가성비 대체 제품을 표로 정리했습니다. 방송 회차와 확인 날짜를 함께 적어 두었습니다.</p>
      <div class="hero-stats">
        <div><strong>{len(items)}</strong><span>정리한 아이템</span></div>
        <div><strong>{len(data["programs"])}</strong><span>방송 프로그램</span></div>
        <div><strong>{len(data["categories"])}</strong><span>카테고리</span></div>
      </div>
      <p class="hero-check">가격 확인일 {e(site["price_checked"])} · 모든 표에 확인 날짜를 함께 적습니다</p>
      </div>
      <aside class="hero-pick" aria-label="많이 찾는 아이템">
        <p class="hero-pick-title">지금 많이 보는 아이템</p>
        <ol>
          {hero_picks}
        </ol>
        <a class="hero-pick-all" href="#아이템">전체 {len(items)}개 보기 →</a>
      </aside>
    </div>
  </section>

  <section class="wrap finder" aria-label="아이템 찾기">
    <div class="finder-head">
      <h2>어떤 아이템을 찾으세요?</h2>
      <p>프로그램·카테고리로 좁히거나, 제품명·출연자 이름으로 검색하세요.</p>
    </div>
    <div class="search-box">
      <label for="q" class="sr-only">아이템 검색</label>
      <input id="q" type="search" placeholder="예: 김신영 냄비, 코베아, 선글라스" autocomplete="off">
      <span class="search-hint" id="result-count" aria-live="polite"></span>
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
    <p class="empty-state" id="empty-state" hidden>조건에 맞는 아이템이 없습니다. 다른 검색어로 시도해 보세요.</p>
  </section>

  <section class="wrap" id="요약표">
    <h2 class="section-title">전체 아이템 한눈에 보기</h2>
    <p class="table-lead">아래 표는 이 사이트에 정리된 아이템의 프로그램·카테고리·확인 가격을 한 번에 보여 줍니다. 가격은 {e(site["price_checked"])} 판매 페이지 기준입니다.</p>
    {summary_table}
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
  apply();
}})();
</script>
</body>
</html>
"""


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

  <h2>광고와 제휴</h2>
  <p>이 사이트는 Google AdSense 광고와 쿠팡 파트너스 등 제휴 링크로 운영됩니다. 제휴 링크를 통해 구매해도 소비자가 내는 금액은 달라지지 않으며, 사이트가 판매처로부터 일정액의 수수료를 받습니다. 제휴 여부와 관계없이 확인된 정보를 같은 기준으로 적습니다.</p>

  <h2>정보의 한계</h2>
  <p>가격과 재고는 확인 시점({e(site["price_checked"])})의 판매 페이지 기준이며 이후 바뀔 수 있습니다. 제품 사양은 제조사·판매처 표기를 인용한 것이므로, 구매 전 최종 확인은 판매 페이지에서 해 주세요. 방송 화면 캡처는 사용하지 않으며, 제품 사진은 각 브랜드 공식몰과 공식 판매처가 공개한 제품 이미지를 ‘어떤 제품인지’ 보여 주는 목적으로만 씁니다. 이미지의 권리는 각 브랜드에 있고, 권리자의 요청이 있으면 해당 이미지를 바로 내립니다.</p>

  <p class="backlink"><a href="index.html">← 전체 아이템 보기</a></p>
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
  <p>이 사이트는 회원가입 기능이 없으며, 이름·전화번호·주민등록번호 같은 개인정보를 직접 수집하지 않습니다. 문의 메일을 보내는 경우 메일 주소와 문의 내용이 수집되며, 이는 답변 목적으로만 사용하고 답변이 끝나면 파기합니다.</p>

  <h2>2. 쿠키와 제3자 광고</h2>
  <p>이 사이트는 Google AdSense를 통해 광고를 게재합니다. Google을 포함한 제3자 광고 사업자는 쿠키를 사용해 이용자가 이 사이트나 다른 사이트를 방문한 기록을 바탕으로 광고를 게재할 수 있습니다. Google의 광고 쿠키 사용으로 Google과 파트너가 이용자에게 적합한 광고를 제공합니다. 이용자는 <a href="https://www.google.com/settings/ads" rel="nofollow noopener" target="_blank">Google 광고 설정</a>에서 맞춤 광고를 해제할 수 있고, <a href="https://www.aboutads.info" rel="nofollow noopener" target="_blank">www.aboutads.info</a>에서 제3자 광고 사업자의 쿠키 사용을 거부할 수 있습니다.</p>

  <h2>3. 제휴 링크</h2>
  <p>이 사이트의 구매 링크에는 쿠팡 파트너스 등 제휴 링크가 포함됩니다. 링크를 통해 구매하면 사이트가 판매처로부터 일정액의 수수료를 받을 수 있으며, 이용자가 지불하는 금액은 달라지지 않습니다. 외부 판매처의 개인정보 처리에는 해당 사이트의 방침이 적용됩니다.</p>

  <h2>4. 접속 기록</h2>
  <p>사이트 운영 서버 또는 호스팅 사업자가 접속 로그, 브라우저 정보, 접속 시간을 자동으로 기록할 수 있습니다. 이 정보는 통계와 보안 목적으로만 사용합니다.</p>

  <h2>5. 이용자의 권리</h2>
  <p>이용자는 자신의 개인정보 열람·정정·삭제를 요청할 수 있습니다. 문의 메일로 요청하면 지체 없이 처리합니다.</p>

  <h2>6. 문의처</h2>
  <p>개인정보 관련 문의: <a href="mailto:{e(site["contact_email"])}">{e(site["contact_email"])}</a></p>

  <h2>7. 방침 변경</h2>
  <p>이 방침이 바뀌면 이 페이지에 변경 날짜와 내용을 게시합니다.</p>

  <p class="backlink"><a href="index.html">← 전체 아이템 보기</a></p>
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
  <p class="lede">제품 정보 정정, 방송 제보, 제휴 문의는 아래 메일로 보내 주세요. 확인 후 2~3일 안에 답변드립니다.</p>

  <h2>메일</h2>
  <p><a class="btn btn-primary" href="mailto:{e(site["contact_email"])}">{e(site["contact_email"])}</a></p>
  <p class="meta">도메인 연결 전에는 위 주소로 발송되지 않을 수 있습니다. 그 경우 사이트 운영자에게 앱 메시지로 알려 주세요.</p>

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

  <p class="backlink"><a href="index.html">← 전체 아이템 보기</a></p>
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
        (site["base_url"] + "/about.html", "0.5", "monthly"),
        (site["base_url"] + "/privacy.html", "0.3", "yearly"),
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
    site = data["site"]
    now = datetime.now(KST).strftime("%a, %d %b %Y %H:%M:%S +0900")
    entries = []
    for it in data["items"]:
        url = f'{site["base_url"]}/items/{it["slug"]}.html'
        entries.append(f"""  <item>
    <title>{e(it["h1"])}</title>
    <link>{e(url)}</link>
    <guid isPermaLink="true">{e(url)}</guid>
    <description>{e(it["lede"])}</description>
    <category>{e(it["category"])}</category>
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

    (ROOT / "index.html").write_text(render_index(data), encoding="utf-8")
    for it in data["items"]:
        (ITEMS_DIR / f'{it["slug"]}.html').write_text(render_item(it, data), encoding="utf-8")
    (ROOT / "about.html").write_text(render_about(data), encoding="utf-8")
    (ROOT / "privacy.html").write_text(render_privacy(data), encoding="utf-8")
    (ROOT / "contact.html").write_text(render_contact(data), encoding="utf-8")
    (ROOT / "robots.txt").write_text(render_robots(site), encoding="utf-8")
    (ROOT / "sitemap.xml").write_text(render_sitemap(data), encoding="utf-8")
    (ROOT / "rss.xml").write_text(render_rss(data), encoding="utf-8")
    render_og_cover(data)

    pages = 3 + len(data["items"])
    print(f"빌드 완료 · 페이지 {pages}개 + sitemap/rss/robots · 아이템 {len(data['items'])}개")


if __name__ == "__main__":
    main()
