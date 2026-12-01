#!/usr/bin/env python3
"""Compatibility wrapper delegating to build_site.py."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_site

load_cases = build_site.load_cases
build_all = build_site.build_all

if __name__ == "__main__":
    sys.exit(build_site.main())
