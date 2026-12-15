#!/usr/bin/env python3
"""2026-12-15 정보부 인계 쿠팡 간편링크 12건(14개 위치) 반영 + P1 문구 정정.

근거 문서
  memory/clones/4930747c-isim19841/pickle/2026-12-15-2222/received/0-bangsongzip-new-links.md
  memory/clones/4930747c-isim19841/pickle/2026-12-15-2222/received/1-site-audit-2026-12-15.md

한 번 실행하면 items.json에 반영되고, 다시 실행해도 같은 결과가 되도록 URL 기준으로 바꾼다.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ITEMS = ROOT / "data" / "items.json"

NEW = {
    # 대체템 CTA
    "alepia-black-soap": {"alt": "https://link.coupang.com/a/jvh106bKBo"},
    "altenbach-xcucine-4l": {"alt": "https://link.coupang.com/a/jvh4o0vGP6"},
    "claymore-selene-lamp": {"alt": "https://link.coupang.com/a/jvh6S6qwPA"},
    "cuckoo-lowcarb-rice-cooker": {"alt": "https://link.coupang.com/a/jvh82fPlLw"},
    "juko-egg-cooker": {"alt": "https://link.coupang.com/a/jvibO6ilvE"},
    "lecreuset-rectangular-plate": {"alt": "https://link.coupang.com/a/jvie2SN5bw"},
    "truecook-square-pan-set": {"alt": "https://link.coupang.com/a/jvigTCeS9k"},
    # 원상품 + 대체템 공용(트루쿡 1개로 3곳: truecook 원상품 / kapka·vitalplant 대체템)
    "kapka-mindpop-pan": {"alt": "https://link.coupang.com/a/jvio1MOpxY",
                          "product": "https://link.coupang.com/a/jvitPY3KQ8"},
    "vitalplant-rollpan": {"alt": "https://link.coupang.com/a/jvio1MOpxY"},
    "chironeck-plus-neck-exerciser": {"alt": "https://link.coupang.com/a/jvimGSCLcq"},
    # 원상품 CTA
    "alepia-black-soap_product": None,  # 아래에서 개별 처리
}

PRODUCT_LINKS = {
    "alepia-black-soap": "https://link.coupang.com/a/jvirxlA8Ky",
    "cuckoo-lowcarb-rice-cooker": "https://link.coupang.com/a/jviwa8G39E",
    "truecook-square-pan-set": "https://link.coupang.com/a/jvio1MOpxY",
}

ALT_NOTE_PATCH = {
    # 상품 단위 간편링크로 바뀐 곳은 '검색'이라고 안내하지 않는다.
    "chironeck-plus-neck-exerciser": (
        "쿠팡파트너스 제휴 링크(홈트인 넥스트레쳐 상품 페이지)입니다. "
        "EVA 폼 재질의 누워서 쓰는 경추 스트레칭기로 판매가는 6,470원대입니다.",
    ),
}

# P1 문구 정정 — 표시 가격이 쿠팡이 아닌 판매처(컬리)에서 확인한 값임을 버튼에 밝힌다.
PRICE_SOURCE = {"truecook-square-pan-set": "판매처"}
ALT_PRICE_SOURCE = {"kapka-mindpop-pan": "컬리", "vitalplant-rollpan": "컬리"}

EVIDENCE_TITLE = {
    # 본문(6인용)과 어긋나던 인용 앵커의 용량 표기를 뺀다(쿠팡 403으로 상품 확인 불가).
    "cuckoo-lowcarb-rice-cooker": ("쿠팡 — 쿠쿠 트윈프레셔 마스터셰프 저당밥솥",
                                   "쿠팡 — 쿠쿠 트윈프레셔 마스터셰프 저당밥솥 10인용"),
}


def main() -> int:
    data = json.loads(ITEMS.read_text(encoding="utf-8"))
    site = data["site"]
    site.setdefault("contact_email", "8s8h8@naver.com")

    log = []
    by_slug = {it["slug"]: it for it in data["items"]}

    for slug, patch in NEW.items():
        if patch is None:
            continue
        item = by_slug[slug]
        alt = item.get("alternative") or {}
        if patch.get("alt") and alt.get("url") != patch["alt"]:
            log.append(f"{slug}: 대체템 {alt.get('url')} → {patch['alt']}")
            alt["url"] = patch["alt"]
            alt["note"] = (alt.get("note", "").replace(
                "쿠팡 검색 결과", "쿠팡 파트너스 제휴 링크"))
        if patch.get("product"):
            for link in item.get("links", []):
                if link.get("kind") == "search":
                    log.append(f"{slug}: 원상품 {link['url']} → {patch['product']}")
                    link["url"] = patch["product"]
                    break

    for slug, url in PRODUCT_LINKS.items():
        item = by_slug[slug]
        links = item.get("links", [])
        if slug == "truecook-square-pan-set":
            target = links[0]
        elif slug == "cuckoo-lowcarb-rice-cooker":
            target = links[0]
        else:  # alepia — 두 번째 링크(쿠팡)와 hero_cta
            target = next(l for l in links if "coupang.com" in l["url"])
        if target["url"] != url:
            log.append(f"{slug}: 원상품 {target['url']} → {url}")
            target["url"] = url
        hero = item.get("hero_cta") or {}
        if hero.get("url") and hero["url"] != url:
            hero["url"] = url

    # 알레피아 — 버튼 가격(39,420원)과 대표 가격(39,410원) 불일치 → 버튼에서 가격을 뺀다.
    alepia = by_slug["alepia-black-soap"]
    hero = alepia.get("hero_cta") or {}
    if "39,420" in (hero.get("label") or ""):
        hero["label"] = "쿠팡에서 알레피아 블랙솝 200ml 보기"
        log.append("alepia-black-soap: hero_cta 문구에서 가격 제거(39,410/39,420 불일치)")

    for slug, note in ALT_NOTE_PATCH.items():
        by_slug[slug]["alternative"]["note"] = note[0]
        log.append(f"{slug}: 대체템 안내 문구 수정")

    for slug, (new_title, old_title) in EVIDENCE_TITLE.items():
        for src in by_slug[slug].get("evidence", []):
            if src.get("title") == old_title:
                src["title"] = new_title
                log.append(f"{slug}: 인용 앵커 '{old_title}' → '{new_title}'")

    for slug, value in PRICE_SOURCE.items():
        by_slug[slug]["price_source"] = value
        log.append(f"{slug}: price_source={value}")
    for slug, value in ALT_PRICE_SOURCE.items():
        by_slug[slug]["alt_price_source"] = value
        log.append(f"{slug}: alt_price_source={value}")

    ITEMS.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"변경 {len(log)}건")
    for line in log:
        print("  -", line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
