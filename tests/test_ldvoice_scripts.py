"""LDVoice's check, bump-version and release scripts (scripts/ldvoice/)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(
        f"ldvoice_{name}", ROOT / "scripts" / "ldvoice" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = _load("check")
bump_version = _load("bump_version")
release = _load("release")


# --- check.py ---------------------------------------------------------------

def test_check_needs_no_bun():
    steps = check.quick_steps() + check.full_steps()
    for _, commands in steps:
        for command, _cwd in commands:
            assert "bun" not in command, command


def test_frontend_tests_are_listed_not_globbed():
    files = check.frontend_tests()
    assert files and all(f.endswith(".test.mjs") and "*" not in f for f in files)


def test_a_missing_tool_fails_its_step_with_a_hint(capsys):
    ok = check.run_step("Electron lint", [(["{vp}", "lint"], ROOT)],
                        tools={}, missing={"vp": "chạy `npm ci` trong thư mục electron"})
    assert not ok
    assert "npm ci" in capsys.readouterr().out


def test_a_failing_command_prints_its_log(capsys):
    ok = check.run_step("Bad", [(["{python}", "-c", "import sys; print('boom'); sys.exit(3)"], ROOT)],
                        tools={"python": __import__("sys").executable}, missing={})
    out = capsys.readouterr().out
    assert not ok and "lỗi" in out and "boom" in out


# --- bump_version.py --------------------------------------------------------

def _fake_repo(tmp_path: Path, *, crlf: bool) -> Path:
    nl = "\r\n" if crlf else "\n"
    files = {
        "package.json": ['{', '  "name": "x",', '  "version": "1.0.2",', '}'],
        "pyproject.toml": ['[project]', 'name = "omnivoice"', 'version = "1.0.2"'],
        "backend/core/version.py": ['_FALLBACK_VERSION = "1.0.2"'],
        "uv.lock": ['[[package]]', 'name = "other"', 'version = "1.0.2"', '',
                    '[[package]]', 'name = "omnivoice"', 'version = "1.0.2"'],
    }
    for name, lines in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((nl.join(lines) + nl).encode())
    return tmp_path


@pytest.mark.parametrize("crlf", [False, True])
def test_bump_changes_all_four_files_and_keeps_line_endings(tmp_path, crlf):
    root = _fake_repo(tmp_path, crlf=crlf)
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    bump_version.bump(root, "1.0.3")
    for path, old in before.items():
        new = path.read_bytes()
        assert new == old.replace(b'"1.0.2"', b'"1.0.3"', 1) or path.name == "uv.lock"
        assert new.count(b"\r\n") == old.count(b"\r\n")
    lock = (root / "uv.lock").read_text()
    assert 'name = "other"\nversion = "1.0.2"' in lock.replace("\r\n", "\n")
    assert 'name = "omnivoice"\nversion = "1.0.3"' in lock.replace("\r\n", "\n")


def test_bump_changes_nothing_when_one_file_lacks_a_version(tmp_path):
    root = _fake_repo(tmp_path, crlf=True)
    (root / "uv.lock").write_text('name = "other"\n')
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    with pytest.raises(SystemExit):
        bump_version.bump(root, "1.0.3")
    assert {p: p.read_bytes() for p in before} == before


def test_the_repo_version_files_are_bumpable(tmp_path):
    for name, _ in bump_version.TARGETS:
        dest = tmp_path / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((ROOT / name).read_bytes())
    bump_version.bump(tmp_path, "9.9.9")
    assert '"version": "9.9.9"' in (tmp_path / "package.json").read_text(encoding="utf-8")


# --- release.py -------------------------------------------------------------

def test_watch_keeps_waiting_when_the_connection_drops(monkeypatch):
    states = iter([{"status": "in_progress"}, {"status": "completed", "conclusion": "success"}])
    monkeypatch.setattr(release, "gh_exe", lambda: "gh")
    monkeypatch.setattr(release.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 1))
    monkeypatch.setattr(release, "run_state", lambda run_id: next(states))
    monkeypatch.setattr(release.time, "sleep", lambda s: None)
    assert release.watch(1)["conclusion"] == "success"


def test_watch_stops_on_a_failed_run(monkeypatch):
    monkeypatch.setattr(release, "gh_exe", lambda: "gh")
    monkeypatch.setattr(release.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0))
    monkeypatch.setattr(release, "run_state",
                        lambda run_id: {"status": "completed", "conclusion": "failure"})
    with pytest.raises(SystemExit, match="failure"):
        release.watch(1)


def _fake_gh(monkeypatch, *, version="1.0.3", tag_exists=False, build=None):
    calls = []

    def gh(*args, check=True):
        calls.append(args)
        if args[:2] == ("auth", "status"):
            return subprocess.CompletedProcess(args, 0, "", "")
        if args[0] == "api" and "contents/package.json" in args[-1]:
            return subprocess.CompletedProcess(args, 0, json.dumps({"version": version}), "")
        if args[0] == "api":
            return subprocess.CompletedProcess(args, 0 if tag_exists else 1, "", "")
        if args[:2] == ("run", "view"):
            return subprocess.CompletedProcess(args, 0, json.dumps(build), "")
        raise AssertionError(f"unexpected gh call {args}")

    monkeypatch.setattr(release, "gh", gh)
    return calls


def test_dry_run_dispatches_nothing(monkeypatch, capsys):
    calls = _fake_gh(monkeypatch)
    monkeypatch.setattr("sys.argv", ["release.py", "1.0.3", "--dry-run"])
    assert release.main() == 0
    assert not any(c[0] == "workflow" for c in calls)
    assert "dry-run" in capsys.readouterr().out


def test_a_version_not_on_main_stops_before_anything(monkeypatch):
    _fake_gh(monkeypatch, version="1.0.2")
    monkeypatch.setattr("sys.argv", ["release.py", "1.0.3", "--dry-run"])
    with pytest.raises(SystemExit, match="1.0.2"):
        release.main()


def test_build_run_id_must_be_a_successful_build(monkeypatch):
    _fake_gh(monkeypatch, build={"workflowName": "Build LDVoice for Windows",
                                 "conclusion": "failure", "status": "completed", "headSha": "x"})
    monkeypatch.setattr("sys.argv", ["release.py", "1.0.3", "--dry-run", "--build-run-id", "5"])
    with pytest.raises(SystemExit, match="5"):
        release.main()


def test_no_terminal_input_cancels_instead_of_crashing(monkeypatch):
    _fake_gh(monkeypatch)
    monkeypatch.setattr("sys.argv", ["release.py", "1.0.3"])

    def no_input(prompt):
        raise EOFError

    monkeypatch.setattr("builtins.input", no_input)
    assert release.main() == 1


def test_the_release_is_tagged_at_the_built_commit():
    workflow = (ROOT / ".github" / "workflows" / "ldvoice-release.yml").read_text(encoding="utf-8")
    assert "--json headSha" in workflow
    assert '--target "$GITHUB_SHA"' not in workflow
