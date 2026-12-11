#!/usr/bin/env python3
"""YouTube 후보 검색 + oEmbed 검증 도우미 (방송집템 영상 임베드 작업용).

python3 tools/yt_probe.py search "<검색어>" [개수]
python3 tools/yt_probe.py check <videoId> [<videoId> ...]
"""
from __future__ import annotations

import json
import re
import sys
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")


def get(url: str, timeout: int = 30) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept-Language": "ko-KR,ko;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def search(q: str, limit: int = 12) -> list[dict]:
    url = "https://www.youtube.com/results?hl=ko&gl=KR&search_query=" + urllib.parse.quote(q)
    html = get(url)
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", html, re.S)
    if not m:
        return []
    data = json.loads(m.group(1))
    out: list[dict] = []

    def walk(node):
        if isinstance(node, dict):
            if "videoRenderer" in node:
                v = node["videoRenderer"]
                try:
                    title = "".join(r.get("text", "") for r in v["title"]["runs"])
                except Exception:
                    title = ""
                snippet = ""
                try:
                    runs = (v.get("detailedMetadataSnippets") or [{}])[0].get(
                        "snippetText", {}).get("runs", [])
                    snippet = "".join(r.get("text", "") for r in runs)
                except Exception:
                    snippet = ""
                out.append({
                    "id": v.get("videoId"),
                    "title": title,
                    "snippet": snippet,
                    "channel": (v.get("ownerText", {}).get("runs") or [{}])[0].get("text", ""),
                    "channel_id": ((v.get("ownerText", {}).get("runs") or [{}])[0]
                                   .get("navigationEndpoint", {})
                                   .get("browseEndpoint", {}).get("browseId", "")),
                    "length": v.get("lengthText", {}).get("simpleText", ""),
                    "views": v.get("viewCountText", {}).get("simpleText", ""),
                    "published": v.get("publishedTimeText", {}).get("simpleText", ""),
                })
            for val in node.values():
                walk(val)
        elif isinstance(node, list):
            for val in node:
                walk(val)

    walk(data)
    return out[:limit]


def oembed(vid: str) -> dict:
    url = ("https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v="
           + vid + "&format=json")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            return {"status": r.status, **json.loads(r.read().decode())}
    except urllib.error.HTTPError as e:
        return {"status": e.code, "error": e.reason}
    except Exception as e:  # noqa: BLE001
        return {"status": 0, "error": str(e)}


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    cmd = sys.argv[1]
    if cmd == "search":
        limit = int(sys.argv[3]) if len(sys.argv) > 3 else 12
        for v in search(sys.argv[2], limit):
            print(f'{v["id"]} | {v["length"]:>7} | {v["published"]:>10} | {v["views"]:>16} | '
                  f'{v["channel"][:30]:<30} | {v["title"]}')
            if v.get("snippet") and "--snippet" in sys.argv:
                print(f'    ↳ {v["snippet"][:300]}')
    elif cmd == "check":
        for vid in sys.argv[2:]:
            o = oembed(vid)
            if o.get("status") == 200:
                print(f'{vid} | OK | {o.get("author_name")} | {o.get("title")}')
            else:
                print(f'{vid} | FAIL {o.get("status")} {o.get("error", "")}')
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
