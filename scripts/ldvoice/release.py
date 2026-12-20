#!/usr/bin/env python3
"""Build LDVoice for Windows on GitHub and publish it as release vX.Y.Z.

    uv run python scripts/ldvoice/release.py 1.0.3            # build, then publish
    uv run python scripts/ldvoice/release.py 1.0.3 --dry-run  # checks only, dispatch nothing

Needs the GitHub CLI (gh), signed in. First checks that package.json on main is
X.Y.Z (run bump_version.py and merge that first) and that tag vX.Y.Z is free,
then asks you to type the tag. Then it dispatches "Build LDVoice for Windows"
(ldvoice-windows.yml) on main, waits for it, checks that the build ran on main
at a commit whose package.json is X.Y.Z, and dispatches ldvoice-release.yml
with that run id and the tag. The release is tagged at the commit the build
ran on, even if main has moved on since.

If the build passed but publishing failed, publish that build again without
rebuilding:

    uv run python scripts/ldvoice/release.py 1.0.3 --build-run-id 123456789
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
BUILD_NAME = "Build LDVoice for Windows"
RELEASE_WORKFLOW = "ldvoice-release.yml"


def gh_exe() -> str:
    exe = shutil.which("gh")
    if exe is None:
        sys.exit("gh chưa được cài. Cài bằng `winget install --id GitHub.cli` "
                 "(hoặc https://cli.github.com), mở terminal mới rồi chạy `gh auth login`.")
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
        if len(new) > 1:
            # Someone else dispatched the same workflow at the same time: guessing
            # could watch, or publish, the wrong run.
            ids = ", ".join(str(i) for i in sorted(new))
            sys.exit(f"Có {len(new)} run {workflow} mới cùng lúc ({ids}), không biết run nào "
                     "là của lệnh này. Xem tab Actions; nếu build đúng đã xong, chạy lại "
                     "với --build-run-id <id>.")
        if new:
            return new.pop()
    sys.exit(f"Đã dispatch {workflow} nhưng không thấy run mới sau 2 phút. Xem tab Actions.")


def run_state(run_id: int) -> dict:
    out = gh("run", "view", str(run_id), "--repo", REPO,
             "--json", "status,conclusion,headSha,headBranch,workflowName").stdout
    return json.loads(out)


def version_at(ref: str) -> str:
    """The version in package.json at `ref` (a branch or a commit) on GitHub."""
    package = gh("api", "-H", "Accept: application/vnd.github.raw",
                 f"repos/{REPO}/contents/package.json?ref={ref}").stdout
    return json.loads(package)["version"]


def check_build(run_id: int, version: str) -> None:
    """Exit unless `run_id` is a successful build on main of exactly `version`.

    Without this an old build, or one from another branch, would be published
    under the new tag.
    """
    build = run_state(run_id)
    if build["workflowName"] != BUILD_NAME or build["conclusion"] != "success":
        sys.exit(f"Run {run_id} không phải một lần build LDVoice thành công.")
    if build["headBranch"] != "main":
        sys.exit(f"Run {run_id} build từ nhánh {build['headBranch']}, không phải main.")
    built = version_at(build["headSha"])
    if built != version:
        sys.exit(f"Run {run_id} build bản {built} (commit {build['headSha'][:7]}), "
                 f"không phải {version}. Chưa phát hành gì.")


def watch(run_id: int) -> dict:
    """Wait for `run_id` to finish; exit unless it succeeded. Returns its state."""
    print(f"https://github.com/{REPO}/actions/runs/{run_id}")
    while True:
        # Output goes straight to the terminal so the progress stays visible.
        subprocess.run([gh_exe(), "run", "watch", str(run_id), "--repo", REPO, "--interval", "60"])
        # `gh run watch` also stops on a dropped connection during a two-hour
        # build, so the run's own state decides, not its exit code.
        state = run_state(run_id)
        if state["status"] == "completed":
            break
        print("Mất kết nối khi theo dõi, run vẫn đang chạy. Theo dõi tiếp sau 1 phút...")
        time.sleep(60)
    if state["conclusion"] != "success":
        sys.exit(f"Run {run_id} kết thúc với {state['conclusion']}. Dừng lại, chưa phát hành gì thêm.")
    return state


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("version", help="version to release, X.Y.Z")
    parser.add_argument("--dry-run", action="store_true", help="run the checks only")
    parser.add_argument("--build-run-id", type=int,
                        help="publish this successful build run instead of building again")
    args = parser.parse_args()
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    if not re.fullmatch(r"\d+\.\d+\.\d+", args.version):
        parser.error(f"phiên bản phải có dạng 1.0.3, không phải {args.version!r}")
    tag = f"v{args.version}"

    if gh("auth", "status", check=False).returncode != 0:
        sys.exit("gh chưa đăng nhập. Chạy: gh auth login")
    on_main = version_at("main")
    if on_main != args.version:
        sys.exit(f"package.json trên main là {on_main}, không phải {args.version}. "
                 "Chạy bump_version.py và đưa lên main trước.")
    tag_lookup = gh("api", f"repos/{REPO}/git/ref/tags/{tag}", check=False)
    if tag_lookup.returncode == 0:
        sys.exit(f"Tag {tag} đã có trên GitHub. Nếu đó là một lần phát hành hỏng, xoá nó bằng "
                 f"`gh release delete {tag} --cleanup-tag --repo {REPO}` rồi chạy lại.")
    # Only "not found" means the tag is free; a network or sign-in error must not.
    if "HTTP 404" not in tag_lookup.stderr:
        sys.exit(f"Không kiểm tra được tag {tag}: {tag_lookup.stderr.strip()}")
    print(f"Kiểm tra đạt: main ở {args.version}, tag {tag} chưa có.")

    if args.build_run_id:
        check_build(args.build_run_id, args.version)
        print(f"Dùng lại bản build ở run {args.build_run_id}.")

    if args.dry_run:
        first = (f"dùng lại run {args.build_run_id}" if args.build_run_id
                 else f"chạy {BUILD_WORKFLOW} trên main, chờ xong")
        print(f"Sẽ {first}, rồi {RELEASE_WORKFLOW} với run_id đó và tag {tag}. "
              "(dry-run: không dispatch gì)")
        return 0
    try:
        answer = input(f"Gõ {tag} để build và phát hành: ").strip()
    except EOFError:
        answer = ""
    if answer != tag:
        print("Đã huỷ.")
        return 1

    if args.build_run_id:
        build_id = args.build_run_id
    else:
        build_id = dispatch_and_find(BUILD_WORKFLOW)
        print(f"Đang build (run {build_id}), có thể mất tới 2 tiếng.")
        watch(build_id)
        # main may have moved on while the build ran.
        check_build(build_id, args.version)
    release_id = dispatch_and_find(RELEASE_WORKFLOW, f"run_id={build_id}", f"tag={tag}")
    print(f"Đang tạo release {tag} (run {release_id}).")
    watch(release_id)
    url = gh("release", "view", tag, "--repo", REPO, "--json", "url", "-q", ".url").stdout.strip()
    print(f"Đã phát hành {tag}: {url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
