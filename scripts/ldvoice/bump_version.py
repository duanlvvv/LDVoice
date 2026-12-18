#!/usr/bin/env python3
"""Set LDVoice's version in all four version files at once.

    uv run python scripts/ldvoice/bump_version.py 1.0.3

Changes the root package.json (the source of truth), pyproject.toml,
backend/core/version.py's _FALLBACK_VERSION and the omnivoice entry in uv.lock,
then runs tests/test_app_version.py to confirm they agree. Commit the result
and get it onto main before running release.py.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# scripts/ comes first so this imports scripts/release.py (shared bump_files),
# not scripts/ldvoice/release.py next to this file.
sys.path.insert(0, str(ROOT / "scripts"))
from release import bump_files  # noqa: E402

# The project's own entry: `name = "omnivoice"` followed by its version line.
_LOCK_ENTRY = re.compile(r'(?m)^(name = "omnivoice"\nversion = ")[^"]+(")')


def bump_lock(root: Path, version: str) -> None:
    path = root / "uv.lock"
    text = path.read_text(encoding="utf-8")
    updated, count = _LOCK_ENTRY.subn(rf"\g<1>{version}\g<2>", text)
    if count != 1:
        sys.exit("Không tìm thấy phiên bản của gói omnivoice trong uv.lock")
    path.write_text(updated, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("version", help="new version, X.Y.Z")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not re.fullmatch(r"\d+\.\d+\.\d+", args.version):
        parser.error(f"phiên bản phải có dạng 1.0.3, không phải {args.version!r}")

    # uv.lock first: it is the one most likely to fail, before anything is changed.
    bump_lock(ROOT, args.version)
    bump_files(ROOT, args.version)
    print(f"Đã đổi phiên bản thành {args.version} trong package.json, pyproject.toml, "
          "backend/core/version.py và uv.lock")
    uv = shutil.which("uv") or "uv"
    return subprocess.run(
        [uv, "run", "pytest", "tests/test_app_version.py", "-q"], cwd=ROOT,
    ).returncode


if __name__ == "__main__":
    sys.exit(main())
