#!/usr/bin/env python3
"""제품 사진 준비: 공식 이미지를 내려받아 assets/items/ 에 맞춰 저장한다.

  python3 tools/prepare_images.py            # 없는 파일만 새로 받기
  python3 tools/prepare_images.py --force    # 전부 다시 받기

원칙
  * 브랜드 공식몰·공식 판매처가 공개한 제품 이미지만 쓴다(방송 캡처·개인 블로그 금지).
  * 흰/회색 배경 스튜디오 컷은 흰색이 살짝 회색으로 찍혀 오는 경우가 많아,
    테두리 배경색을 흰색으로 맞추는 화이트포인트 보정만 한다(제품 형태·색은 그대로).
  * 긴 변 1000px, JPEG 품질 86으로 줄여 페이지 로딩을 가볍게 유지한다.
"""

from __future__ import annotations

import argparse
import os
import statistics
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "assets" / "items"
MAX_SIDE = 1000
QUALITY = 86
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

# slug: (원본 이미지 URL, 출처 표기, 카드 채우기 여부)
SOURCES: dict[str, tuple[str, str, bool]] = {
    "vitalplant-rollpan": (
        "https://thumbnail6.coupangcdn.com/thumbnails/remote/720x720ex/image/retail/images/"
        "277675936580288-9adfa579-86ec-4190-8a5a-c1824a180166.jpg",
        "바이탈플랜트 공식 판매처 상품 이미지", False),
    "altenbach-xcucine-4l": (
        "https://altenbach.co.kr/web/product/big/202512/c4ec1ad2aef960bed9a5b737ff57ae8e.jpg",
        "알텐바흐 공식몰 제품 이미지", False),
    "kapka-mindpop-pan": (
        "https://cdn.shopify.com/s/files/1/0473/7794/0642/files/"
        "MP12700-1_7b4e44fb-149e-49b0-b3de-d8cd1dc107b1.jpg?v=1791371710",
        "캅카(KAPKA) 공식 제품 이미지", False),
    "kovea-xon-burner": (
        "https://img.danuri.io/catalog-image/055/226/012/71801828ae4e49a1b659a08879bc6258.jpg",
        "코베아 엑스온 제품 이미지", False),
    "truecook-square-pan-set": (
        "https://3p-image.kurly.com/hdims/resize/%5E%3E720x%3E936/cropcenter/720x936/quality/85/"
        "src/files/19bc3556-3781-43bd-9b96-1f5666a6a7a7/d537c8ef-2e7a-4974-b453-6b5992dc1411.png",
        "트루쿡 공식 판매처 상품 이미지", True),
    "nothyang-bangjja-jeongol": (
        "https://contents.sixshop.com/uploadedFiles/143798/product/image_1663308054869.jpg",
        "놋향 공식몰 제품 이미지", True),
    "juko-egg-cooker": (
        "https://shop-phinf.pstatic.net/20250602_207/1748832922612yA3Sd_JPEG/"
        "29464245438405452_2135464012.jpg",
        "주코(ZUCO) 공식 판매처 제품 이미지", True),
    "daiso-cateye-sunglasses": (
        "https://cdn.daisomall.co.kr/file/PD/20260422/"
        "9TPD4caTscHedKOf6au81073827_00_009TPD4caTscHedKOf6au8.jpg",
        "다이소몰 제품 이미지", False),
    "cuckoo-lowcarb-rice-cooker": (
        "https://img.ssfshop.com/goods/TECH/25/03/31/GRMW25033158479_0_ORGINL_20250331143920522.jpg",
        "쿠쿠 공식 판매처 제품 이미지", False),
    "ninja-crispi-airfryer": (
        "https://www.costco.co.kr/medias/sys_master/images/h74/hd2/469903676506142.jpg",
        "닌자 크리스피 공식 판매처 제품 이미지", True),
    "claymore-selene-lamp": (
        "https://cafe24img.poxo.com/prism001/web/product/big/202609/"
        "2f17dfe5b25b8a2cde3e99381dacd0c6.jpg",
        "크레모아 공식 판매처(프리즘) 제품 이미지", False),
    "fiego-hipseat": (
        "https://prs.ohousecdn.com/apne2/any/uploads/productions/v1-226663104966784.jpg?w=1200",
        "피에고 공식몰 제품 이미지", True),
    "scrubdaddy-mommy": (
        "https://img.29cm.co.kr/item/202507/11f057f06e2066e1afc0bf6b9fc4bcbf.jpg?width=1200&format=jpg",
        "스크럽대디 공식 브랜드 스토어 제품 이미지", False),
    "lavikit-soktubl-capsule": (
        "https://3p-image.kurly.com/hdims/resize/%5E%3E720x%3E936/cropcenter/720x936/quality/85/"
        "src/files/4a1ab575-6923-4d9a-b2d5-1f7248eda32d/fa6bd354-db3c-4791-8798-9b93e6847217.jpg",
        "라비킷 공식 제품 이미지", False),
    "lecreuset-rectangular-plate": (
        "https://godomall.speedycdn.net/db91a44a8a38cc549da55f235f745882/goods/1100007387/"
        "image/option/addGoods_66Gc7KaI7L+87Lig_077.jpg",
        "르크루제 공식몰 제품 이미지", False),
    "comet-yangen-pot": (
        "https://thumbnail.coupangcdn.com/thumbnails/remote/640x640ex/image/"
        "1025_amir_coupang_oct_80k/3272/2ec5082192c0c3e1dac09bbdab316d733f621767056cad9b952760e41d73.jpg",
        "코멧 상품 이미지", False),
    "tefal-secure-neo-4l": (
        "https://thumbnail8.coupangcdn.com/thumbnails/remote/490x490ex/image/vendor_inventory/"
        "3462/73f5540a5c5338f9757ad25f30484bcc7c568f865eda1bdfcdf7e8a6d069.jpg",
        "테팔 공식 판매처 제품 이미지", False),
    "baesung-bs4332-speaker": (
        "https://ecimg.cafe24img.com/pg406b16128897048/bsaudiokr/web/product/big/20250612/"
        "16de0ddf24ec5311f7aa356368aea722.jpg",
        "배성오디오 공식몰 제품 이미지", False),
    "joart-half-tree": (
        "https://t4a.coupangcdn.com/thumbnails/remote/1000x1000ex/image/retail/images/"
        "14121126485688-d3523aac-3509-42cf-bce4-e915f4bb5f0a.jpg",
        "조아트 공식 판매처 상품 이미지", False),
    "retro-phone-handset": (
        "https://ads-partners.coupang.com/image1/oKIq-tOiWAA-f53goLSL1QiRli-4AvpyDstN5Sfd7a1SRMPtGsmTBobgxdZ4Is2wc1yDUNFP_eufTSaBRfbTvjmHonabwuaEF1R2eXGVcI1q9rh1T7sBgiMnvkqp0VfRSMjqmZU-ET5bxatu2BEdqpV6aQ3gHbmv7rzS_yoSOwTefTcWKfB1cuTbilOMA2YXHJGYDsOeI5J1yExoDOJWv_ZMNiJP14SV4y56T4-FhLRunb-h-kEC6FXmO42VasFh98vAboyXXqiLVGM_qMPdyrS3ykbNLEhuvyOHVFfkPJtbLdde6o4RkWk7rITVqCHhPnlJZ6K1gO2fa1GEIIvkyYfWFDgGGnjRzMMhc1MuOFZvODStfZf63eHPo7fEfmv9-KjWQUTzHCx8NSwdATLCYUw5XgRC6Q-_MNTedipIVo7Xyk_0CvXywW2YaTKIgvjYM_zlipTuHR6BOEBfNDqPrLCs48Anc-Rmke7YKFqQBO5BIDK2VWmtcPxXLmLUUZAl4vcBI7lnVXR84XyzWaTzPA3GbDg0AGzj",
        "UB(유비코퍼레이션) 공식 판매처(쿠팡) 제품 이미지", False),
}


def fetch(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["curl", "-sS", "-L", "-m", "60", "-A", UA, "-o", str(dest), url],
        check=True,
    )


def border_color(im: Image.Image) -> tuple[int, int, int]:
    """테두리에서 밝은 배경 픽셀의 중앙값을 구한다."""
    w, h = im.size
    pixels = []
    step = max(1, min(w, h) // 120)
    for x in range(0, w, step):
        pixels += [im.getpixel((x, 1)), im.getpixel((x, h - 2))]
    for y in range(0, h, step):
        pixels += [im.getpixel((1, y)), im.getpixel((w - 2, y))]
    light = [p for p in pixels if min(p) >= 210]
    if len(light) < len(pixels) * 0.6:
        return (255, 255, 255)
    return tuple(int(statistics.median(c)) for c in zip(*light))  # type: ignore[return-value]


def normalize_white(im: Image.Image) -> Image.Image:
    """밝은 배경색을 흰색으로 끌어올린다(제품 형태·색은 유지)."""
    r, g, b = border_color(im)
    if min(r, g, b) >= 252:
        return im
    luts = [
        [min(255, round(v * 255 / max(c, 1))) for v in range(256)]
        for c in (r, g, b)
    ]
    return im.point(luts[0] + luts[1] + luts[2])


def prepare(slug: str, url: str, force: bool) -> str:
    out = OUT_DIR / f"{slug}.jpg"
    if out.exists() and not force:
        return "skip"
    cache = ROOT / ".cache" / "src" / f"{slug}"
    fetch(url, cache)
    im = Image.open(cache)
    if im.mode in ("RGBA", "LA", "P"):
        rgba = im.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.split()[-1])
        im = bg
    else:
        im = im.convert("RGB")
    im = normalize_white(im)
    w, h = im.size
    scale = min(1.0, MAX_SIDE / max(w, h))
    if scale < 1.0:
        im = im.resize((round(w * scale), round(h * scale)), Image.LANCZOS)
    im.save(out, "JPEG", quality=QUALITY, optimize=True, progressive=True)
    return f"{im.size[0]}x{im.size[1]} {os.path.getsize(out) // 1024}KB"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="이미 있는 파일도 다시 받는다")
    args = ap.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for slug, (url, _credit, _cover) in SOURCES.items():
        try:
            print(f"{slug:32} {prepare(slug, url, args.force)}")
        except Exception as exc:  # noqa: BLE001
            print(f"{slug:32} 실패: {exc}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
