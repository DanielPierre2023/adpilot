"""Offline regression tests. No network, stored recordings or provider charges."""
from unittest.mock import patch, Mock

from adpilot.twin import scripts, timing
from adpilot.providers.video_router import WaveSpeedProvider


def test_fast_path_observes_deadlines_and_rechecks_state():
    job = dict(kind="twin.render", accountId="a", status="queued", attempts=0, runAfter=0)
    later = dict(job, runAfter=4)
    with patch.object(scripts.jobs, "get", side_effect=[job, later, later]), \
            patch.object(scripts.time, "time", side_effect=[0, 0, 4]), \
            patch.object(scripts.time, "sleep") as sleep, \
            patch.object(scripts.jobs, "run_one", side_effect=[later, {"status": "succeeded"}]) as run:
        scripts._follow_render("job", "a")
        sleep.assert_called_once_with(4)
        assert run.call_count == 2


def test_no_fast_claim_across_accounts_or_after_retry():
    job = dict(kind="twin.render", accountId="a", status="queued", attempts=0, runAfter=0)
    for change in [dict(accountId="b"), dict(status="running"), dict(kind="other"),
                   dict(attempts=1), dict(status="failed")]:
        with patch.object(scripts.jobs, "get", return_value={**job, **change}), \
                patch.object(scripts.jobs, "run_one") as run:
            scripts._follow_render("job", "a")
            run.assert_not_called()
    with patch.object(scripts.jobs, "get", return_value=job), \
            patch.object(scripts.jobs, "run_one", return_value=None) as run:
        scripts._follow_render("job", "a")
        run.assert_called_once_with(job)


def test_limited_capacity_falls_back_to_cron():
    with patch.dict(scripts.os.environ, ADPILOT_CRON_SECRET="test", ADPILOT_JOBS_INPROCESS="0"), \
            patch.object(scripts, "_fast_slots") as slots, patch.object(scripts.threading, "Thread") as thread:
        slots.acquire.return_value = False
        scripts._wake_render({"status": "queued"})
        thread.assert_not_called()
        slots.acquire.return_value = True
        thread.return_value.start.side_effect = RuntimeError()
        scripts._wake_render({"status": "queued"})
        slots.release.assert_called_once()


def test_audio_container_and_prompt():
    assert "Romanian" in scripts._talk_prompt({}, "ro-RO")
    assert scripts._talk_prompt({}, "fr") == scripts.TALK_PROMPT
    for audio, mime in [(b"RIFF1234WAVEdata", "audio/wav"), (b"ID3", "audio/mpeg")]:
        provider = Mock(spec=WaveSpeedProvider)
        provider._MODEL_RE = WaveSpeedProvider._MODEL_RE
        WaveSpeedProvider.submit_twin_avatar(provider, "wavespeed-ai/infinitetalk-fast",
                                             b"png", "image/png", audio, "test", "9:16", "key")
        provider._upload.assert_called_with(audio, mime, "key", "speech")


def test_repeated_numbers_and_sentence_boundary():
    text = "În zona 3. Zona 3, oameni! Nu acolo, nu dincolo, ci zona 3! Mâine venim."
    levels = []
    for voice, gap in [(68, 21), (58, 25), (46, 18), (52, 17), (52, 25), (50, 0)]:
        levels.extend([900]*voice + [0]*gap)
    words = timing.align(text, levels)
    assert [w.text for w in words] == text.split()
    assert words[-2].start == (len(levels)-50)/50
    assert all(a.start < a.end <= b.start for a, b in zip(words, words[1:]))


def test_click_before_greeting_does_not_light_caption():
    words = timing.align("Bună! Mâine.", [500] + [0]*10 + [800]*20 + [0]*20 + [800]*24)
    assert [w.start for w in words] == [.22, 1.02]


def test_foreground_detail_is_opt_in_and_backdrop_only_is_blurred():
    from adpilot.video.fit import ffmpeg_fit
    default = ffmpeg_fit(1080, 1920, 540, 720)
    assert "lanczos" not in default
    graph = ffmpeg_fit(1080, 1920, 540, 720, presenter=True)
    background, foreground = graph.split("[fitB]scale")
    assert "boxblur" in background and "scale=540:960" in background
    assert "lanczos" in foreground and "blur" not in foreground
    matched = ffmpeg_fit(1080, 1920, 540, 960, presenter=True)
    assert "lanczos" in matched and "blur" not in matched


def test_pronunciation_and_subtitle_text_remain_separate():
    sc = {"text": "În Micro 3, mâine!"}
    assert scripts.spoken_text({"language": "ro"}, sc) == "În micro trei, mâine!"
    assert sc["text"] == "În Micro 3, mâine!"
