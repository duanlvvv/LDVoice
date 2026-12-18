#!/usr/bin/env python3
"""Build LDVoice for Windows on GitHub and publish it as release vX.Y.Z.

    uv run python scripts/ldvoice/release.py 1.0.3            # build, then publish
    uv run python scripts/ldvoice/release.py 1.0.3 --dry-run  # checks only, dispatch nothing

Needs the GitHub CLI (gh), signed in. First checks that package.json on main is
X.Y.Z (run bump_version.py and merge that first) and that tag vX.Y.Z is free,
then asks you to type the tag. Then it dispatches "Build LDVoice for Windows"
(ldvoice-windows.yml) on main, waits for it, and dispatches ldvoice-release.yml
with that run id and the tag.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time

REPO = "duanlvvv/LDVoice"
BUILD_WORKFLOW = "ldvoice-windows.yml"
RELEASE_WORKFLOW = "ldvoice-release.yml"


def gh_exe() -> str:
    exe = shutil.which("gh")
    if exe is None:
        sys.exit("gh chưa được cài: https://cli.github.com")
    return exe


def gh(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(
        [gh_exe(), *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if check and result.returncode != 0:
        sys.exit(f"gh {' '.join(args[:2])} lỗi: {result.stderr.strip()}")
    return result


def workflow_run_ids(workflow: str) -> set[int]:
    out = gh("run", "list", "--repo", REPO, "--workflow", workflow, "--branch", "main",
             "--event", "workflow_dispatch", "--limit", "20", "--json", "databaseId").stdout
    return {run["databaseId"] for run in json.loads(out)}


def dispatch_and_find(workflow: str, *fields: str) -> int:
    """Dispatch `workflow` on main and return the id of the run it started."""
    before = workflow_run_ids(workflow)
    extra = [arg for field in fields for arg in ("-f", field)]
    gh("workflow", "run", workflow, "--repo", REPO, "--ref", "main", *extra)
    # The dispatch call returns no run id; the new run appears in the list shortly.
    for _ in range(24):
        time.sleep(5)
        new = workflow_run_ids(workflow) - before
        if new:
            return max(new)
    sys.exit(f"Đã dispatch {workflow} nhưng không thấy run mới sau 2 phút. Xem tab Actions.")


def watch(run_id: int) -> None:
    print(f"https://github.com/{REPO}/actions/runs/{run_id}")
    # Output goes straight to the terminal so the progress stays visible.
    status = subprocess.run(
        [gh_exe(), "run", "watch", str(run_id), "--repo", REPO,
         "--exit-status", "--interval", "60"],
    ).returncode
    if status != 0:
        sys.exit(f"Run {run_id} không thành công. Dừng lại, chưa phát hành gì thêm.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("version", help="version to release, X.Y.Z")
    parser.add_argument("--dry-run", action="store_true", help="run the checks only")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not re.fullmatch(r"\d+\.\d+\.\d+", args.version):
        parser.error(f"phiên bản phải có dạng 1.0.3, không phải {args.version!r}")
    tag = f"v{args.version}"

    if gh("auth", "status", check=False).returncode != 0:
        sys.exit("gh chưa đăng nhập. Chạy: gh auth login")
    package = gh("api", "-H", "Accept: application/vnd.github.raw",
                 f"repos/{REPO}/contents/package.json?ref=main").stdout
    on_main = json.loads(package)["version"]
    if on_main != args.version:
        sys.exit(f"package.json trên main là {on_main}, không phải {args.version}. "
                 "Chạy bump_version.py và đưa lên main trước.")
    if gh("api", f"repos/{REPO}/git/ref/tags/{tag}", check=False).returncode == 0:
        sys.exit(f"Tag {tag} đã có trên GitHub.")
    print(f"Kiểm tra đạt: main ở {args.version}, tag {tag} chưa có.")

    if args.dry_run:
        print(f"Sẽ chạy: {BUILD_WORKFLOW} trên main, chờ xong, rồi "
              f"{RELEASE_WORKFLOW} với run_id đó và tag {tag}. (dry-run: không dispatch gì)")
        return 0
    if input(f"Gõ {tag} để build và phát hành: ").strip() != tag:
        print("Đã huỷ.")
        return 1

    build_id = dispatch_and_find(BUILD_WORKFLOW)
    print(f"Đang build (run {build_id}), có thể mất tới 2 tiếng.")
    watch(build_id)
    release_id = dispatch_and_find(RELEASE_WORKFLOW, f"run_id={build_id}", f"tag={tag}")
    print(f"Đang tạo release {tag} (run {release_id}).")
    watch(release_id)
    url = gh("release", "view", tag, "--repo", REPO, "--json", "url", "-q", ".url").stdout.strip()
    print(f"Đã phát hành {tag}: {url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
