"""AI video production: provider shots -> edit (VideoDoc) -> ffmpeg assembly.

* ``adpilot/providers/video_router.py`` — generative providers (Veo 3.1 via the
  Gemini API, Kling 3.0 and Seedance 2.0 via fal.ai, Runway Gen-4.5) behind one
  submit/poll/download interface, with failover and BYO/house key selection.
* :mod:`adpilot.video.build`    — director spec -> editable :class:`VideoDoc`.
* :mod:`adpilot.video.pipeline` — the ``video.render`` background job (submit,
  poll, download, assemble, store; reserve/commit/release of credits).
* :mod:`adpilot.video.assemble` — ffmpeg stitching, captions, logo, end card,
  music and voice-over, per output aspect.
* :mod:`adpilot.video.music`, :mod:`adpilot.video.tts` — audio beds and voice-over.
* :mod:`adpilot.video.serve`    — HTTP Range streaming of stored MP4s.
* :mod:`adpilot.video.fetch`    — SSRF-guarded, size-bounded media downloads.
"""
