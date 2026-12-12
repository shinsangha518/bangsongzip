#!/usr/bin/env python3
"""python3 verify.py — 사이트 루트에서 실행하는 자체 점검.

실제 점검 규칙은 tools/verify.py 하나에만 두고, 여기서는 그 파일을 그대로 실행한다.
(Python 3.12에서도 같게 동작하도록 runpy를 쓴다.)
"""

import runpy
from pathlib import Path

if __name__ == "__main__":
    target = Path(__file__).resolve().parent / "tools" / "verify.py"
    runpy.run_path(str(target), run_name="__main__")
