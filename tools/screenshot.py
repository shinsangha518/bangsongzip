#!/usr/bin/env python3
"""로컬 렌더링으로 미리보기 PNG를 만든다.

필요: playwright 파이썬 패키지 + Chrome for Testing(chrome-headless-shell).
브라우저 경로는 환경변수 CHROME_PATH 로 바꿀 수 있다.

  LD_LIBRARY_PATH=/workspace/.cache/cft/libs/usr/lib/x86_64-linux-gnu \
  python3 tools/screenshot.py

긴 페이지는 한 번에 캡처되지 않아(Protocol error), 화면 크기만큼 스크롤하며
찍은 조각을 이어 붙인다. 이어 붙일 때 상단 고정 헤더가 반복되지 않도록
헤더의 sticky 를 잠시 해제한다.
"""

from __future__ import annotations

import os
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
CHROME = os.environ.get(
    "CHROME_PATH",
    "/workspace/.cache/cft/chrome-headless-shell-linux64/chrome-headless-shell",
)

SHOTS = [
    ("index.html", "preview_home.png", 1440, 1000),
    ("index.html", "preview_home_mobile.png", 390, 844),
    ("items/vitalplant-rollpan.html", "preview_item.png", 1440, 1000),
    ("items/vitalplant-rollpan.html", "preview_item_mobile.png", 390, 844),
]

MAX_VIEWPORT_H = 1200


def capture(page, out: Path, width: int, viewport_h: int) -> int:
    """페이지 전체를 PNG로 저장하고 실제 높이를 돌려준다."""
    try:
        page.screenshot(path=str(out), full_page=True)
        return page.evaluate("document.documentElement.scrollHeight")
    except Exception:
        pass

    # 이어 붙이기 전에 레이아웃을 고정한다: 고정 헤더 해제 + 지연 로딩 이미지 모두 불러오기
    page.evaluate("""() => {
        document.documentElement.style.scrollBehavior = 'auto';
        const header = document.querySelector('.site-header');
        if (header) header.style.position = 'static';
        document.querySelectorAll('img[loading="lazy"]').forEach(img => {
            img.loading = 'eager';
            if (!img.complete) img.src = img.src;
        });
    }""")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(500)
    total = page.evaluate("document.documentElement.scrollHeight")

    step = min(viewport_h, MAX_VIEWPORT_H)
    page.set_viewport_size({"width": width, "height": step})
    page.wait_for_timeout(200)
    total = page.evaluate("document.documentElement.scrollHeight")

    canvas = Image.new("RGB", (width, total), "white")
    parts: list[Path] = []
    y = 0
    while y < total:
        page.evaluate(f"window.scrollTo({{top: {y}, behavior: 'instant'}})")
        page.wait_for_timeout(260)
        part = out.with_name(f".{out.stem}_part{len(parts)}.png")
        page.screenshot(path=str(part))
        parts.append(part)
        y += step

    top = 0
    for part in parts:
        with Image.open(part) as im:
            img = im.convert("RGB")
            canvas.paste(img, (0, top))
            top += img.height
        part.unlink(missing_ok=True)
    canvas.crop((0, 0, width, total)).save(out)
    return total


def main() -> None:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=CHROME,
            args=["--no-sandbox", "--font-render-hinting=none"],
        )
        for page_file, out, width, height in SHOTS:
            page = browser.new_page(viewport={"width": width, "height": height},
                                    device_scale_factor=1)
            page.goto((ROOT / page_file).as_uri(), wait_until="load")
            page.wait_for_timeout(700)
            total = capture(page, ROOT / out, width, height)
            print(f"{out}: {width}x{total}")
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
