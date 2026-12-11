#!/usr/bin/env python3
"""items.json의 링크 URL을 쿠팡 파트너스 제휴 링크로 교체한다.

사용법:
    python3 tools/apply_affiliate_links.py mapping.json [--dry-run]

mapping.json 은 다음 두 형태를 모두 받는다.
  {"https://www.coupang.com/vp/products/8266336555": "https://link.coupang.com/a/XXXX"}
  {"vitalplant-rollpan": "https://link.coupang.com/a/XXXX"}   # 슬러그(링크가 1개인 아이템)
아이템 links[] 중 URL이 일치하는 항목의 url만 바꾸고, note 끝에 제휴 링크 표시를 남긴다.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ITEMS = ROOT / "data" / "items.json"


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    if len(args) != 1:
        print(__doc__)
        return 2
    raw = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    # 값이 비었거나 "_"로 시작하는 키는 건너뛴다(템플릿 안내문 보호)
    mapping = {k: v for k, v in raw.items() if not k.startswith("_") and str(v).strip()}
    data = json.loads(ITEMS.read_text(encoding="utf-8"))

    by_url = {k: v for k, v in mapping.items() if k.startswith("http")}
    by_slug = {k: v for k, v in mapping.items() if not k.startswith("http")}

    changed, missing, ambiguous = 0, [], []
    matched_keys = set()
    for item in data["items"]:
        links = item.get("links", [])
        if item["slug"] in by_slug:
            if len(links) != 1:
                ambiguous.append((item["slug"], len(links)))
            else:
                links[0]["url"] = by_slug[item["slug"]]
                links[0]["note"] = (links[0].get("note", "") + " · 쿠팡 파트너스 제휴 링크").strip(" ·")
                matched_keys.add(item["slug"])
                changed += 1
        for link in links:
            if link.get("url") in by_url:
                matched_keys.add(link["url"])
                link["url"] = by_url[link["url"]]
                link["note"] = (link.get("note", "") + " · 쿠팡 파트너스 제휴 링크").strip(" ·")
                changed += 1

    missing = [k for k in mapping if k not in matched_keys]
    unset = [k for k in raw if not k.startswith("_") and not str(raw[k]).strip()]

    print(f"교체 {changed}건" + (" (dry-run, 저장 안 함)" if dry else ""))
    if ambiguous:
        print("링크가 2개 이상이라 슬러그 매핑을 건너뜀:", ambiguous)
    if missing:
        print("items.json에서 찾지 못한 매핑 키:", missing)
    if unset:
        print(f"아직 링크가 비어 있는 원본 URL {len(unset)}건")

    if not dry and changed:
        ITEMS.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("저장:", ITEMS.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
