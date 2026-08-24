#!/usr/bin/env python3
"""Run daily job search."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.main import run_daily


if __name__ == "__main__":
    asyncio.run(run_daily())
