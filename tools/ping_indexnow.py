#!/usr/bin/env python3
"""IndexNow 색인 통보 — 사이트맵의 URL을 검색엔진에 알린다.

  python3 tools/ping_indexnow.py                 # sitemap.xml 전체 URL 전송
  python3 tools/ping_indexnow.py --dry-run       # 전송 없이 페이로드만 확인
  python3 tools/ping_indexnow.py --url https://bangsongzip.kr/guides/nahonsan.html
  python3 tools/ping_indexnow.py --limit 5       # 앞에서 5개만

키 파일은 저장소 루트의 {32자리 소문자 hex}.txt 이고, 내용은 키 문자열 그대로다.
IndexNow는 200(성공)·202(키 검증 대기)를 정상 응답으로 본다.

색인 통보는 색인을 보장하지 않는다. 구글은 IndexNow에 참여하지 않으므로
네이버·빙·얀덱스 등 참여 검색엔진에만 반영된다.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
HOST = "bangsongzip.kr"
ENDPOINT = "https://api.indexnow.org/indexnow"
KEY_RE = re.compile(r"^[0-9a-f]{32}$")
MAX_URLS = 10000


def find_key() -> str:
    """루트의 {key}.txt 파일을 찾아 키를 돌려준다. 파일 내용도 키와 같아야 한다."""
    candidates = sorted(p for p in ROOT.glob("*.txt") if KEY_RE.match(p.stem))
    valid = [p for p in candidates if p.read_text(encoding="utf-8").strip() == p.stem]
    if not valid:
        raise SystemExit(
            "IndexNow 키 파일이 없습니다. secrets.token_hex(16)으로 32자리 hex 키를 만들어 "
            "저장소 루트에 {키}.txt 로 저장하세요(내용은 키 한 줄)."
        )
    if len(valid) > 1:
        names = ", ".join(p.name for p in valid)
        raise SystemExit(f"IndexNow 키 파일이 여러 개입니다: {names} — 하나만 남기세요.")
    return valid[0].stem


def sitemap_urls(path: Path) -> list[str]:
    """sitemap.xml의 <loc> 목록."""
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    tree = ElementTree.parse(path)
    return [loc.text.strip() for loc in tree.getroot().findall("sm:url/sm:loc", ns) if loc.text]


def main() -> int:
    parser = argparse.ArgumentParser(description="IndexNow에 sitemap.xml URL을 통보한다.")
    parser.add_argument("--url", action="append", default=[], help="추가로 보낼 URL(여러 번 사용 가능)")
    parser.add_argument("--sitemap", default=str(ROOT / "sitemap.xml"), help="사이트맵 경로")
    parser.add_argument("--limit", type=int, default=0, help="앞에서 N개만 전송(0=전체)")
    parser.add_argument("--dry-run", action="store_true", help="전송하지 않고 페이로드만 출력")
    args = parser.parse_args()

    key = find_key()
    urls = sitemap_urls(Path(args.sitemap)) + args.url
    urls = list(dict.fromkeys(urls))  # 순서 유지 중복 제거
    if args.limit > 0:
        urls = urls[: args.limit]
    urls = [u for u in urls if u.startswith(f"https://{HOST}/")]
    if len(urls) > MAX_URLS:
        urls = urls[:MAX_URLS]
    if not urls:
        print("전송할 URL이 없습니다. sitemap.xml을 확인하세요.")
        return 1

    payload = {
        "host": HOST,
        "key": key,
        "keyLocation": f"https://{HOST}/{key}.txt",
        "urlList": urls,
    }
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    print(f"IndexNow 전송 준비 · 키 {key} · URL {len(urls)}개")
    for u in urls[:5]:
        print("  -", u)
    if len(urls) > 5:
        print(f"  ... 외 {len(urls) - 5}개")

    if args.dry_run:
        print("\n[dry-run] 전송하지 않았습니다.")
        return 0

    request = urllib.request.Request(
        ENDPOINT,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": f"{HOST}-indexnow/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            status = response.status
            text = response.read().decode("utf-8", "replace").strip()
    except urllib.error.HTTPError as exc:
        status = exc.code
        text = exc.read().decode("utf-8", "replace").strip()
    except urllib.error.URLError as exc:
        print(f"요청 실패: {exc.reason}")
        return 1

    print(f"\nHTTP {status}")
    if text:
        print(text[:1000])
    if status in (200, 202):
        return 0
    reasons = {
        400: "잘못된 요청(JSON·필드 형식 확인)",
        403: "키 검증 실패 — {key}.txt가 200으로 제공되는지 확인",
        422: "URL이 host와 맞지 않음",
        429: "요청 과다 — 나중에 다시 시도",
    }
    print(reasons.get(status, "예상하지 못한 응답"))
    return 1


if __name__ == "__main__":
    sys.exit(main())
