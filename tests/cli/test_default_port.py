"""The command shipped with the desktop app finds that app, not a source backend."""
import json
from pathlib import Path
import sys

from voicestudio_cli import config

PORTS = json.loads((Path(__file__).parents[2] / 'config/app.json').read_text(encoding='utf-8'))['ports']


def _default_url(monkeypatch, frozen):
    for name in ('OMNIVOICE_PORT', 'OMNIVOICE_API_KEY', 'VOICESTUDIO_URL'):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(config, 'load_config', dict)
    monkeypatch.setattr(sys, 'frozen', frozen, raising=False)
    return config.connection(None)[0]


def test_default_port_follows_the_installation(monkeypatch):
    assert _default_url(monkeypatch, True) == f"http://127.0.0.1:{PORTS['desktop']}"
    assert _default_url(monkeypatch, False) == f"http://127.0.0.1:{PORTS['backend']}"
