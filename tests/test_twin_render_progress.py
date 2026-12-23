"""Verify progress without provider calls or paid renders."""
from pathlib import Path
from types import SimpleNamespace

from adpilot import entitlements, gallery, twin
from adpilot.twin import scripts, timing
from adpilot.video import assemble


def test_render_milestones_across_formats(monkeypatch):
    events = []
    ctx = SimpleNamespace(progress=lambda pct, stage: events.append((pct, stage)))
    monkeypatch.setattr(entitlements, "plan_of", lambda aid: "free")
    monkeypatch.setattr(entitlements, "plan", lambda plan: {})
    monkeypatch.setattr(gallery, "load_video", lambda ref: b"scene")
    monkeypatch.setattr(gallery, "load_audio", lambda ref: b"voice")
    monkeypatch.setattr(gallery, "save_video", lambda *a, **kw: ("id", "url"))
    monkeypatch.setattr(scripts.pl, "_mark", lambda data, source: data)
    monkeypatch.setattr(twin, "provenance_record", lambda rec: {})
    calls = []

    def fake_narration(path, text, *, language):
        calls.append((text, language))
        return 8.0, []

    monkeypatch.setattr(timing, "narration", fake_narration)
    monkeypatch.setattr(scripts.romanian, "levels", lambda path: [])
    monkeypatch.setattr(scripts.romanian, "scene_trim", lambda *args: 0.)
    monkeypatch.setattr(scripts.romanian, "verify_export", lambda *args: None)

    def fake_export(spot, workdir, output, on_step):
        for _ in range(len(spot.scenes) + 2):
            on_step()
        Path(output).write_bytes(b"export")
        return {}

    monkeypatch.setattr(assemble, "assemble", fake_export)
    rec = {"language": "ro", "aspects": list(scripts.ASPECTS),
           "scenes": [{"text": "Bună", "render": {"brollId": "b"}}, {"text": "Mâine"}]}
    assert len(scripts._assemble_all(rec, {}, "tenant", ctx)) == 4
    assert calls == [("Bună", "ro"), ("Mâine", "ro")]
    values = [value for value, _ in events]
    assert values == sorted(values) and values[0] == 80 and values[-1] == 99
    for aspect in scripts.ASPECTS:
        assert [msg.split()[0] for _, msg in events if aspect in msg] == (
            ["twin.cut"] * 4 + ["twin.join", "twin.encode", "twin.verify", "twin.store"])
