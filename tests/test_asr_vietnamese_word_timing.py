"""WhisperX's default Vietnamese aligner has no trained CTC head. Its random output
packed 11 s of speech into the first 2 s, so every dub cue was mistimed."""

from types import SimpleNamespace

from services import asr_backend


def test_untrained_vietnamese_aligner_is_never_loaded():
    assert asr_backend.load_align_model("vi", "cpu") is None


def test_vietnamese_uses_whisper_word_timing(monkeypatch):
    words = [
        SimpleNamespace(word=" Xin", start=0.4, end=0.8),
        SimpleNamespace(word=" chào.", start=9.0, end=9.6),
    ]
    native = [SimpleNamespace(text=" Xin chào.", start=0.4, end=9.6, words=words)]
    asr = SimpleNamespace(
        transcribe=lambda audio, **kw: {
            "segments": [{"text": "Xin chào.", "start": 0.0, "end": 11.0}],
            "language": "vi",
        },
        model=SimpleNamespace(transcribe=lambda audio, **kw: (iter(native), None)),
    )
    backend = asr_backend.WhisperXBackend.__new__(asr_backend.WhisperXBackend)
    backend._asr, backend._device = asr, "cpu"
    monkeypatch.setattr(backend, "_ensure_asr", lambda: None)
    monkeypatch.setattr(asr_backend, "_decode_audio_16k_mono", lambda path: b"")

    result = backend.transcribe("clip.wav")

    assert [(w["start"], w["end"]) for w in result["segments"][0]["words"]] == [
        (0.4, 0.8),
        (9.0, 9.6),
    ]
