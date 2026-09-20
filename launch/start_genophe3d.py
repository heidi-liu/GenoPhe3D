#!/usr/bin/env python3
"""便捷启动入口：``python start_genophe3d.py``。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from genophe3d.app import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
