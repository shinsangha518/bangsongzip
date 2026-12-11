#!/usr/bin/env python3
"""items.json의 제휴 링크(link.coupang.com)가 실제로 열리는지 확인한다.

사용법: python3 tools/check_affiliate_links.py
각 링크에 GET 1회를 보내 상태코드와 최종 도착 호스트만 본다(반복 요청 금지).
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ITEMS = ROOT / "data" / "items.json"


def head(url: str) -> str:
    out = subprocess.run(
        ["curl", "-s", "-o", "/dev/null", "-m", "20",
         "-A", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
         "-w", "%{http_code} %{redirect_url}", url],
        capture_output=True, text=True,
    ).stdout.strip()
    return out


def main() -> int:
    data = json.loads(ITEMS.read_text(encoding="utf-8"))
    rows = []
    for item in data["items"]:
        for link in item.get("links", []):
            url = link.get("url", "")
            if "link.coupang.com" in url:
                rows.append((item["slug"], link.get("label", ""), url, head(url)))
    if not rows:
        print("link.coupang.com 제휴 링크가 아직 없습니다.")
        return 0
    for slug, label, url, res in rows:
        code = res.split()[0] if res else "000"
        mark = "✓" if code in ("200", "301", "302") else "✗"
        print(f"{mark} {code}  {slug:<28} {url}")
    bad = [r for r in rows if not (r[3].split()[0] in ("200", "301", "302"))]
    print(f"\n확인 {len(rows)}건 · 문제 {len(bad)}건")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
