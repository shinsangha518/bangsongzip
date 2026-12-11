#!/usr/bin/env python3
"""방송집템 16개 아이템에 검증된 유튜브 영상(video) 필드를 넣는다.

- 모든 영상은 oEmbed(https://www.youtube.com/oembed) 200 응답으로 존재·임베드 가능을 확인한다.
- 영상 제목·채널명은 oEmbed 응답값을 그대로 쓴다(직접 타이핑하지 않는다).

python3 tools/add_videos_2026_12.py
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ITEMS = ROOT / "data" / "items.json"

# slug -> (video_id, 짧은 표시용 제목, 영상 설명 note)
PICKS: dict[str, tuple[str, str, str]] = {
    "vitalplant-rollpan": (
        "nsR9Cmea4ZM",
        "나혼자산다 653회 김신영의 아침 삼겹살 먹방 (MBC 260626)",
        "김신영이 삼겹살을 굽고 김치볶음밥까지 차려 먹던 장면입니다. 자동회전냄비 롤팬이 나온 653회 방송분의 공식 클립입니다.",
    ),
    "altenbach-xcucine-4l": (
        "vLNQ40pvCDY",
        "나 혼자 산다 668회 LA갈비 김치찜 한상 (MBC 261009)",
        "김신영이 LA갈비 김치찜을 만들고 류혜영과 함께 먹던 장면입니다. 저압 냄비가 나온 668회 방송분의 공식 클립입니다.",
    ),
    "kapka-mindpop-pan": (
        "lrPoNQTp1wo",
        "나혼자산다 261120 김신영표 감자칩 피자·김치 손칼국수",
        "감자칩 피자에 이어 김치 손칼국수를 만들어 먹던 장면입니다. 김치칼국수를 담아 낸 법랑 냄비가 나온 방송분의 공식 클립입니다.",
    ),
    "kovea-xon-burner": (
        "OzJfzxE2lKw",
        "전참시 260620 박은영·박은경 자매의 떡볶이 전투",
        "박은영 셰프가 쌍둥이 언니와 집에서 떡볶이를 해 먹던 장면입니다. 식탁에서 떡볶이를 끓인 휴대용 가스 버너가 나온 403회 방송분의 공식 클립입니다.",
    ),
    "truecook-square-pan-set": (
        "hw3G9SLtcJ8",
        "트루쿡 X 박은영 셰프 — 매일 쓰는 팬",
        "제조사 공식 채널이 박은영 셰프와 함께 만든 영상입니다. 방송에 나온 사각팬 세트와 같은 브랜드의 멀티핸들 제품을 다룹니다.",
    ),
    "nothyang-bangjja-jeongol": (
        "qL7RBdr4bj4",
        "놋향 방짜유기 유기그릇 소개와 세척·관리법",
        "놋향 방짜유기 그릇을 소개하며 세척과 관리법을 설명하는 영상입니다. 전골 불고기판과 같은 브랜드·소재(방짜유기) 제품의 관리에 참고할 수 있습니다.",
    ),
    "juko-egg-cooker": (
        "A-9qeGWZQoU",
        "전참시 240720 이국주의 화이트 주방 브런치",
        "이국주가 하얀 주방에서 브런치를 만들던 전참시 240720 방송분입니다. 계란찜기가 소개된 2024년 7월 방송 회차의 공식 클립이라, 방송에 나온 주방과 요리 분위기를 함께 볼 수 있습니다.",
    ),
    "daiso-cateye-sunglasses": (
        "WE83xGLwdM8",
        "나혼자산다 260710 유리의 제주도 집과 스쿠터 라이딩",
        "유리가 제주 집에서 스쿠터를 타고 다니던 방송분입니다. 캣아이 선글라스가 화제가 된 2026년 7월 방송의 공식 클립입니다.",
    ),
    "cuckoo-lowcarb-rice-cooker": (
        "7zS82H7Amfo",
        "나혼자산다 261009 김신영의 밥과 LA갈비 김치찜",
        "김신영이 지은 밥을 류혜영이 계속 리필해 먹던 장면입니다. 저당질 밥솥으로 지은 밥이 나온 668회 방송분의 공식 클립입니다.",
    ),
    "ninja-crispi-airfryer": (
        "uVm7Oi_ujds",
        "전참시 260530 이영자의 제철 꽃게 요리",
        "이영자가 텃밭에서 딴 채소와 제철 꽃게로 요리해 먹던 방송분입니다. 에어프라이어로 꽃게 요리를 하던 400회 방송의 공식 클립입니다.",
    ),
    "claymore-selene-lamp": (
        "fkhBbqtkV-0",
        "나혼자산다 240614 도영·공명의 반딧불 캠핑",
        "도영·공명 형제가 반딧불을 보러 가서 버스 정류장에 테이블을 펼쳐 저녁을 먹던 장면입니다. 셀레네 램프가 나온 550회 방송분의 공식 클립입니다.",
    ),
    "fiego-hipseat": (
        "CdcSPzZ8KAw",
        "피에고 공식 — 힙시트 사용 시기와 착용법",
        "제조사 공식 채널이 힙시트를 언제 어떻게 쓰는지 설명하는 영상입니다. 방송에서 소개된 것과 같은 피에고 힙시트 제품입니다.",
    ),
    "scrubdaddy-mommy": (
        "RD0g6z3RT-M",
        "최화정의 쿠팡 '찐애정템' 공개 (스크럽대디)",
        "최화정이 쿠팡에서 사서 잘 쓰는 물건을 소개한 영상입니다. 영상 태그와 설명란에 스크럽대디가 표기돼 있습니다.",
    ),
    "lavikit-soktubl-capsule": (
        "kJoyULMviXc",
        "최화정의 2026 하반기 잘산템 대공개 (라비킷 쏙터블)",
        "최화정이 2026년 하반기 잘 쓴 물건을 소개하며 라비킷 쏙터블을 직접 쓰는 세제로 언급한 영상입니다.",
    ),
    "lecreuset-rectangular-plate": (
        "nlD7UPliQQo",
        "나혼자산다 653회 김신영의 아침 삼겹살·김치볶음밥",
        "김신영이 구운 삼겹살을 접시에 담아 김치볶음밥까지 차려 먹던 장면입니다. 빨간 직사각 접시가 나온 653회 방송분의 공식 클립입니다.",
    ),
    "comet-yangen-pot": (
        "bh4XBQEYwaE",
        "나혼자산다 588회 요리왕 김대호의 나물밥·냉이 라면",
        "김대호가 나물밥을 짓고 냉이 라면을 끓여 먹던 588회(2025년 3월 21일) 방송분의 공식 클립입니다. 노란 양은냄비가 나온 장면입니다.",
    ),
}

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")


def oembed(vid: str) -> dict:
    url = ("https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v="
           + vid + "&format=json")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        if r.status != 200:
            raise RuntimeError(f"oEmbed {r.status} for {vid}")
        return json.loads(r.read().decode())


def main() -> int:
    data = json.loads(ITEMS.read_text(encoding="utf-8"))
    missing = []
    for item in data["items"]:
        pick = PICKS.get(item["slug"])
        if not pick:
            missing.append(item["slug"])
            continue
        vid, label, note = pick
        meta = oembed(vid)  # 실패하면 여기서 멈춘다 — 확인되지 않은 영상은 넣지 않는다.
        item["video"] = {
            "url": f"https://www.youtube.com/watch?v={vid}",
            "video_id": vid,
            "title": meta["title"],
            "channel": meta["author_name"],
            "label": label,
            "note": note,
            "embeddable": True,
            "checked": "2026-12-12",
        }
        print(f'  ✓ {item["slug"]:<32} {vid}  {meta["author_name"]}')
    if missing:
        print("영상 미지정:", missing)
    ITEMS.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("items.json 갱신 완료")
    return 0


if __name__ == "__main__":
    sys.exit(main())
