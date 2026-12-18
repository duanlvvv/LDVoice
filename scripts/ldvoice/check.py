#!/usr/bin/env python3
"""Run LDVoice's local checks and print one line per step.

    uv run python scripts/ldvoice/check.py          # quick: lint, typecheck, small tests
    uv run python scripts/ldvoice/check.py --full   # also the full pytest and Electron suites

LDVoice has no test CI, so this is the gate before a release. Exits 1 if any
step fails; a failed step prints the end of its log.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOG_TAIL = 30

QUICK = [
    ("Ruff + ty", ["bun", "run", "lint:py"]),
    ("Version files", ["uv", "run", "pytest", "tests/test_app_version.py", "-q"]),
    ("Frontend tests", ["node", "--test", "tests/frontend/*.test.mjs"]),
    ("Electron typecheck", ["bun", "run", "--cwd", "electron", "typecheck"]),
    ("Electron lint", ["bun", "run", "--cwd", "electron", "lint"]),
]
FULL = [
    ("pytest tests", ["uv", "run", "pytest", "tests/", "-q", "-n", "auto"]),
    ("pytest backend/tests", ["uv", "run", "pytest", "backend/tests/", "-q"]),
    ("Electron tests", ["bun", "run", "--cwd", "electron", "test"]),
]


def run_step(name: str, command: list[str]) -> bool:
    print(f"{name} ".ljust(24, "."), end=" ", flush=True)
    # On Windows bun and node may be .cmd shims, which subprocess cannot start by
    # bare name; shutil.which resolves them.
    exe = shutil.which(command[0])
    if exe is None:
        print(f"lỗi ({command[0]} chưa được cài)")
        return False
    result = subprocess.run(
        [exe, *command[1:]], cwd=ROOT, capture_output=True,
        text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode == 0:
        print("đạt")
        return True
    print("lỗi")
    lines = (result.stdout + result.stderr).rstrip().splitlines()
    for line in lines[-LOG_TAIL:]:
        print(f"    {line}")
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--full", action="store_true", help="also run the full test suites")
    args = parser.parse_args()
    # Vietnamese output must not crash a Windows console in a legacy code page.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    steps = QUICK + FULL if args.full else QUICK
    failed = [name for name, command in steps if not run_step(name, command)]
    if failed:
        print(f"{len(failed)}/{len(steps)} bước lỗi: {', '.join(failed)}")
        return 1
    print(f"Tất cả {len(steps)} bước đạt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
