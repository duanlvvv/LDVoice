"""Fetching an engine's source survives a moved upstream and a bad download.

CosyVoice 3 failed to install on Windows with "Fetched source at … has no
requirements.txt". Three things lined up:

- The depth-1 clone holds only upstream's branch tip. Upstream had moved past
  the reviewed commit, so ``git checkout <commit>`` failed ("unable to read
  tree") and every install fell back to the source tarball.
- The tarball's result was trusted as unpacked. One that arrived incomplete
  failed the install outright instead of being fetched again.
- The checkout was required to hold upstream's requirements.txt, a file the
  installer never reads: CosyVoice's dependencies come from the requirements
  file shipped with the app.
"""
import io
import os
import tarfile
from pathlib import Path

os.environ.setdefault("OMNIVOICE_MODEL", "test")
os.environ.setdefault("OMNIVOICE_DISABLE_FILE_LOG", "1")

import pytest


@pytest.fixture
def si(monkeypatch, tmp_path):
    import importlib

    module = importlib.import_module("services.sidecar_install")
    monkeypatch.setattr(module, "DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(module, "_jobs", {})
    for spec in module.SPECS.values():
        monkeypatch.setenv(spec.env_var, "")
        monkeypatch.delenv(spec.env_var)
    return module


def _tarball(top: str, files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for rel, data in files.items():
            info = tarfile.TarInfo(f"{top}/{rel}")
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    return buf.getvalue()


class _Stream:
    def __init__(self, payload: bytes):
        self._payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def raise_for_status(self):
        return None

    def iter_bytes(self):
        yield self._payload


# CosyVoice's tree as the sidecar uses it, without upstream's requirements.txt.
_COSYVOICE_FILES = {
    "cosyvoice/__init__.py": b"",
    "cosyvoice/cli/__init__.py": b"",
    "cosyvoice/cli/cosyvoice.py": b"class AutoModel: pass\n",
    "cosyvoice/cli/model.py": b"# model\n",
    "README.md": b"# CosyVoice\n",
}


def _serve(monkeypatch, payloads: list[bytes]) -> list[str]:
    import httpx

    urls: list[str] = []

    def stream(method, url, **kw):
        urls.append(url)
        return _Stream(payloads[min(len(urls), len(payloads)) - 1])

    monkeypatch.setattr(httpx, "stream", stream)
    return urls


def _fake_spec(si, **over):
    fields = dict(
        engine_id="fake-side", display_name="Fake Sidecar",
        repo_url="https://github.com/example/fake-side.git",
        tarball_url="https://github.com/example/fake-side/archive/abc.tar.gz",
        checkout_dirname="fake-side", env_var="OMNIVOICE_FAKE_SIDE_DIR",
        probe_module="fake_side",
    )
    fields.update(over)
    return si.SidecarSpec(**fields)


def test_cosyvoice_source_does_not_need_upstreams_requirements_file(monkeypatch, si):
    """The user's error: a CosyVoice source without requirements.txt was refused."""
    spec = si.get_spec("cosyvoice")
    monkeypatch.setattr(si.shutil, "which", lambda name: None)
    urls = _serve(monkeypatch, [_tarball("CosyVoice-074ca6dc", _COSYVOICE_FILES)])

    job = si._new_job("cosyvoice")
    si._fetch_main_source(spec, job)

    checkout = si.managed_checkout(spec)
    assert (checkout / "cosyvoice" / "cli" / "cosyvoice.py").is_file()
    assert si._source_present(spec, checkout)
    assert urls == [spec.tarball_url]
    # The dependencies come from the requirements file shipped with the app.
    bundled = Path(spec.install_args[1])
    assert spec.install_args[0] == "-r" and bundled.is_file()
    assert "{checkout}/requirements.txt" not in spec.install_args


def test_an_existing_cosyvoice_checkout_is_still_accepted(si):
    """Installs made before this fix are never fetched again."""
    spec = si.get_spec("cosyvoice")
    checkout = si.managed_checkout(spec)
    for rel in (*_COSYVOICE_FILES, "requirements.txt"):
        (checkout / rel).parent.mkdir(parents=True, exist_ok=True)
        (checkout / rel).write_bytes(b"x")
    (checkout / si._SOURCE_REVISION_MARKER).write_text(f"{spec.source_revision}\n", encoding="utf-8")
    assert si._source_present(spec, checkout)


def test_a_tarball_that_unpacks_incomplete_is_deleted_and_downloaded_again(monkeypatch, si):
    """The first unpack loses a file (an antivirus holding it, a cut-off copy)."""
    spec = _fake_spec(si)
    files = {"pyproject.toml": b"[project]\nname='fake'\n", "fake_side/__init__.py": b"x = 1\n"}
    monkeypatch.setattr(si.shutil, "which", lambda name: None)
    urls = _serve(monkeypatch, [_tarball("fake-side-abc", files)])

    real_move = si.shutil.move
    moves = []

    def lossy_move(src, dst):
        moves.append(dst)
        result = real_move(src, dst)
        if len(moves) == 1:
            (Path(dst) / "pyproject.toml").unlink()
        return result

    monkeypatch.setattr(si.shutil, "move", lossy_move)
    job = si._new_job(spec.engine_id)
    si._fetch_main_source(spec, job)

    checkout = si.managed_checkout(spec)
    assert (checkout / "pyproject.toml").is_file()
    assert urls == [spec.tarball_url, spec.tarball_url]
    assert any("downloading again" in line for line in job["log"])


def test_a_lost_file_the_layout_check_does_not_name_is_also_noticed(monkeypatch, si):
    spec = _fake_spec(si)
    files = {"pyproject.toml": b"[project]\n", "fake_side/__init__.py": b"x = 1\n"}
    monkeypatch.setattr(si.shutil, "which", lambda name: None)
    urls = _serve(monkeypatch, [_tarball("fake-side-abc", files)])
    real_move = si.shutil.move
    calls = []

    def lossy_move(src, dst):
        calls.append(dst)
        result = real_move(src, dst)
        if len(calls) == 1:
            (Path(dst) / "fake_side" / "__init__.py").unlink()
        return result

    monkeypatch.setattr(si.shutil, "move", lossy_move)
    si._fetch_main_source(spec, si._new_job(spec.engine_id))
    assert (si.managed_checkout(spec) / "fake_side" / "__init__.py").is_file()
    assert len(urls) == 2


def test_a_download_that_stays_incomplete_names_the_missing_file(monkeypatch, si):
    spec = _fake_spec(si)
    monkeypatch.setattr(si.shutil, "which", lambda name: None)
    urls = _serve(monkeypatch, [_tarball("fake-side-abc", {"README.md": b"hi\n"})])

    with pytest.raises(si._StepError) as caught:
        si._fetch_main_source(spec, si._new_job(spec.engine_id))
    assert "pyproject.toml" in str(caught.value)
    assert spec.env_var in caught.value.remediation
    assert len(urls) == si._TARBALL_ATTEMPTS


def test_a_moved_upstream_branch_still_gets_the_reviewed_commit_by_git(monkeypatch, si):
    """The clone holds only the branch tip; the reviewed commit is fetched by id."""
    spec = si.get_spec("cosyvoice")
    argvs = []

    def fake_git(job, argv, *, timeout, env=None, **_kw):
        argvs.append(argv[1:] if argv[1] != "-C" else argv[3:])
        if argv[1] == "clone":
            checkout = Path(argv[-1])
            for rel in _COSYVOICE_FILES:
                (checkout / rel).parent.mkdir(parents=True, exist_ok=True)
                (checkout / rel).write_bytes(b"x")
            return 0
        if argv[3:] == ["checkout", "--detach", spec.source_revision]:
            return 128  # fatal: unable to read tree
        return 0

    def no_tarball(*args, **kwargs):
        pytest.fail("the reviewed commit was reachable by git")

    monkeypatch.setattr(si.shutil, "which", lambda name: "/usr/bin/git" if name == "git" else None)
    monkeypatch.setattr(si, "_run_logged", fake_git)
    monkeypatch.setattr(si, "_fetch_tarball", no_tarball)

    job = si._new_job("cosyvoice")
    si._fetch_main_source(spec, job)

    assert ["fetch", "--depth", "1", "origin", spec.source_revision] in argvs
    assert argvs[-1] == ["checkout", "--detach", "FETCH_HEAD"]
    assert si._job_step(job, "fetch_source")["detail"] == "git clone"
    assert si._source_present(spec, si.managed_checkout(spec))


def test_a_helper_source_that_unpacks_incomplete_is_downloaded_again(monkeypatch, si):
    """CosyVoice's Matcha-TTS, PyWorld and World come from tarballs too."""
    extra = si.ExtraSource(
        path="third_party/Sub", revision="abc123",
        tarball_url="https://example.test/sub.tar.gz", required_path="sub/__init__.py",
    )
    spec = _fake_spec(si, extra_sources=(extra,))
    checkout = si.managed_checkout(spec)
    (checkout).mkdir(parents=True)
    urls = _serve(monkeypatch, [_tarball("sub-abc123", {"sub/__init__.py": b"", "sub/core.py": b"x\n"})])
    real_move = si.shutil.move
    calls = []

    def lossy_move(src, dst):
        calls.append(dst)
        result = real_move(src, dst)
        if len(calls) == 1:
            (Path(dst) / "sub" / "core.py").unlink()
        return result

    monkeypatch.setattr(si.shutil, "move", lossy_move)
    si._ensure_extra_sources(spec, si._new_job(spec.engine_id), checkout)
    assert (checkout / "third_party" / "Sub" / "sub" / "core.py").is_file()
    assert urls == [extra.tarball_url, extra.tarball_url]
