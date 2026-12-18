#!/usr/bin/env python3
"""Run LDVoice's local checks and print one line per step.

    uv run python scripts/ldvoice/check.py          # quick: lint, typecheck, small tests
    uv run python scripts/ldvoice/check.py --full   # also the full pytest and Electron suites

LDVoice has no test CI, so this is the gate before a release. Exits 1 if any
step fails; a failed step prints the end of its log.

Needs uv and Node.js, plus `electron/node_modules` (install it once with
`npm ci` or `bun install` in electron/). Bun itself is not needed: every step
calls the tool directly instead of going through a package.json script.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ELECTRON = ROOT / "electron"
LOG_TAIL = 30
# A hung step must not stall the gate forever; the full pytest run is the longest.
STEP_TIMEOUT = 60 * 60

# A step is a list of (command, working directory) run in order; it fails at the
# first command that fails. "{uv}", "{node}", "{tsc}" and "{vp}" are resolved at run time.
Step = tuple[str, list[tuple[list[str], Path]]]


def frontend_tests() -> list[str]:
    # Passing the files instead of a glob: Windows has no shell to expand it.
    return sorted(str(p.relative_to(ROOT)) for p in (ROOT / "tests" / "frontend").glob("*.test.mjs"))


def quick_steps() -> list[Step]:
    return [
        ("Ruff", [(["{uv}", "run", "ruff", "check"], ROOT)]),
        ("ty", [(["{uv}", "run", "ty", "check", "--exit-zero-on-warning"], ROOT)]),
        ("Version files", [(["{uv}", "run", "pytest", "tests/test_app_version.py", "-q"], ROOT)]),
        ("Frontend tests", [(["{node}", "--test", *frontend_tests()], ROOT)]),
        ("Electron typecheck", [
            (["{node}", "{tsc}", "--noEmit", "-p", "tsconfig.node.json"], ELECTRON),
            (["{node}", "{tsc}", "--noEmit", "-p", "tsconfig.web.json"], ELECTRON),
        ]),
        ("Electron lint", [(["{vp}", "lint"], ELECTRON)]),
    ]


def full_steps() -> list[Step]:
    return [
        ("pytest tests", [(["{uv}", "run", "pytest", "tests/", "-q", "-n", "auto"], ROOT)]),
        ("pytest backend/tests", [(["{uv}", "run", "pytest", "backend/tests/", "-q"], ROOT)]),
        ("Electron tests", [
            (["{node}", "tests/locale-encoding.mjs"], ELECTRON),
            (["{node}", "tests/locale-source-keys.mjs"], ELECTRON),
            (["{node}", "tests/locale-coverage.mjs"], ELECTRON),
            (["{node}", "tests/locale-source-keys-partial.test.mjs"], ELECTRON),
            (["{vp}", "test", "--run"], ELECTRON),
            (["{vp}", "test", "--run", "--config", "vite.shared.config.ts"], ELECTRON),
        ]),
    ]


def resolve_tools() -> tuple[dict[str, str], dict[str, str]]:
    """Return (found tools, missing tool -> how to get it)."""
    found: dict[str, str] = {}
    missing: dict[str, str] = {}
    # On Windows node and uv may be .cmd/.exe shims that subprocess cannot start
    # by bare name; shutil.which resolves them.
    for name, hint in (("uv", "cài uv: https://docs.astral.sh/uv/"),
                       ("node", "cài Node.js: https://nodejs.org")):
        exe = shutil.which(name)
        if exe:
            found[name] = exe
        else:
            missing[name] = hint
    tsc = ELECTRON / "node_modules" / "typescript" / "bin" / "tsc"
    vp = shutil.which("vp", path=str(ELECTRON / "node_modules" / ".bin"))
    no_modules = "chưa có electron/node_modules: chạy `npm ci` trong thư mục electron"
    if tsc.is_file():
        found["tsc"] = str(tsc)
    else:
        missing["tsc"] = no_modules
    if vp:
        found["vp"] = vp
    else:
        missing["vp"] = no_modules
    return found, missing


def run_step(name: str, commands: list[tuple[list[str], Path]],
             tools: dict[str, str], missing: dict[str, str]) -> bool:
    print(f"{name} ".ljust(24, "."), end=" ", flush=True)
    needed = {part[1:-1] for command, _ in commands for part in command
              if part.startswith("{") and part.endswith("}")}
    absent = sorted(needed & missing.keys())
    if absent:
        print(f"lỗi ({missing[absent[0]]})")
        return False
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "FORCE_COLOR": "0", "NO_COLOR": "1"}
    for command, cwd in commands:
        argv = [tools.get(part[1:-1], part) if part.startswith("{") else part for part in command]
        try:
            result = subprocess.run(
                argv, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                errors="replace", env=env, timeout=STEP_TIMEOUT, stdin=subprocess.DEVNULL,
            )
        except subprocess.TimeoutExpired:
            print(f"lỗi (quá {STEP_TIMEOUT // 60} phút: {' '.join(command)})")
            return False
        if result.returncode != 0:
            print("lỗi")
            lines = (result.stdout + result.stderr).rstrip().splitlines()
            for line in lines[-LOG_TAIL:]:
                print(f"    {line}")
            return False
    print("đạt")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--full", action="store_true", help="also run the full test suites")
    args = parser.parse_args()
    # Vietnamese output must not crash a Windows console in a legacy code page.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")

    tools, missing = resolve_tools()
    steps = quick_steps() + (full_steps() if args.full else [])
    failed = [name for name, commands in steps if not run_step(name, commands, tools, missing)]
    if failed:
        print(f"{len(failed)}/{len(steps)} bước lỗi: {', '.join(failed)}")
        return 1
    print(f"Tất cả {len(steps)} bước đạt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
