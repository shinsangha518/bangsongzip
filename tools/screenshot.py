#!/usr/bin/env python3
"""로컬 렌더링으로 미리보기 PNG를 만든다.

필요: playwright 파이썬 패키지 + Chrome for Testing(chrome-headless-shell).
브라우저 경로는 환경변수 CHROME_PATH 로 바꿀 수 있다.

  LD_LIBRARY_PATH=/workspace/.cache/cft/libs/usr/lib/x86_64-linux-gnu \
  python3 tools/screenshot.py
"""

from __future__ import annotations

import os
from pathlib import Path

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
            page.wait_for_timeout(350)
            page.screenshot(path=str(ROOT / out), full_page=True)
            height_px = page.evaluate("document.documentElement.scrollHeight")
            print(f"{out}: {width}x{height_px}")
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
