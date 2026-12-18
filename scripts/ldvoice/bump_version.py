#!/usr/bin/env python3
"""Set LDVoice's version in all four version files at once.

    uv run python scripts/ldvoice/bump_version.py 1.0.3

Changes the root package.json (the source of truth), pyproject.toml,
backend/core/version.py's _FALLBACK_VERSION and the omnivoice entry in uv.lock,
then runs tests/test_app_version.py to confirm they agree. Commit the result
and get it onto main before running release.py.

Every file is checked before any is written, so a file it cannot read leaves
all four unchanged. Line endings are kept as they are (CRLF on a Windows checkout).
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# (file, pattern): group 1 is the text before the version, group 2 the closing quote.
TARGETS = [
    ("package.json", r'(?m)^(\s*"version":\s*")[^"]+(")'),
    ("pyproject.toml", r'(?m)^(version\s*=\s*")[^"]+(")'),
    ("backend/core/version.py", r'(?m)^(_FALLBACK_VERSION\s*=\s*")[^"]+(")'),
    # The project's own entry: `name = "omnivoice"` followed by its version line.
    ("uv.lock", r'(?m)^(name = "omnivoice"\r?\nversion = ")[^"]+(")'),
]


def read(path: Path) -> str:
    # newline="" keeps \r\n as it is, so the file is rewritten byte for byte
    # apart from the version.
    with path.open(encoding="utf-8", newline="") as fh:
        return fh.read()


def bump(root: Path, version: str) -> list[str]:
    """Write `version` into every target; return the names changed."""
    updated: dict[Path, str] = {}
    for name, pattern in TARGETS:
        path = root / name
        if not path.is_file():
            raise SystemExit(f"Không thấy {name}")
        new, count = re.subn(pattern, rf"\g<1>{version}\g<2>", read(path), count=1)
        if count != 1:
            raise SystemExit(f"Không tìm thấy phiên bản trong {name}; chưa đổi file nào")
        updated[path] = new
    for path, text in updated.items():
        with path.open("w", encoding="utf-8", newline="") as fh:
            fh.write(text)
    return [name for name, _ in TARGETS]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("version", help="new version, X.Y.Z")
    args = parser.parse_args()
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    if not re.fullmatch(r"\d+\.\d+\.\d+", args.version):
        parser.error(f"phiên bản phải có dạng 1.0.3, không phải {args.version!r}")

    names = bump(ROOT, args.version)
    print(f"Đã đổi phiên bản thành {args.version} trong {', '.join(names)}", flush=True)
    uv = shutil.which("uv")
    if uv is None:
        print("Chưa có uv nên chưa chạy tests/test_app_version.py")
        return 1
    return subprocess.run(
        [uv, "run", "pytest", "tests/test_app_version.py", "-q"], cwd=ROOT,
    ).returncode


if __name__ == "__main__":
    sys.exit(main())
