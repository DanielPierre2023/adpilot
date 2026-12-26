# Video localization

Open **Video localization** in Studio or ask the agent for the localization skill. Its action opens the editor. It has no authority to buy narration or publish an ad.

1. Select the brand and one of its existing videos, or confirm rights and upload an MP4 up to 32 MB. A saved version references its original media. Keep that video available.
2. Select the source and target languages. Import plain UTF-8 SRT or WebVTT with timestamps, or add timed lines manually. The editor supports English, French, German, Greek and Romanian. Use a separate saved version per language.
3. Translate blank lines or enter the translation yourself. Automatic translation uses the account writer and the existing copy meter. A configured provider can charge for translation. Partial results from completed batches remain in the editor. Save a draft before leaving.
4. Review the source and translated text side by side. Adjust the boundaries in seconds. Click the waveform to seek on clips up to three minutes with decodable sound. Enter pronunciation only when narration should differ from the displayed text.
5. Check the offer and approve a version. This freezes a snapshot. Later changes require a fresh approval. Reopen an older version to return to a previous take. Each user with campaign management rights is responsible for checking facts, context, names and rights. Studio approval only confirms the language edit. Existing client review and publication requirements still apply.
6. Export target-only or bilingual subtitle files. For an MP4 choose the full video or an eligible excerpt and one of 9:16, 16:9, 1:1 or 4:5. The picture is fitted with padding. The target captions are burned in. Clip timestamps start from zero. The job never requests new presenter footage.
7. For optional AI narration, confirm the displayed credit quote for each new line. The account's stock speech service runs in a background job. Listen to the take before enabling replacement audio. This replaces the entire soundtrack, including background sound. The preview plays the natural voice. The final mix can adjust speed between 0.90× and 1.10× and borrow up to 250 ms of silence. Shorten lines that exceed the available space. This feature does not alter mouth motion.

## Bounds and operations

- Each import supports up to 300 ordered, non-overlapping lines within 30 minutes. Each line is 200 ms or longer. An MP4 handles up to 100 lines and 180 seconds, with a 64 MB output limit. A maximum of three non-overlapping 15–30 second excerpts can be suggested using sentence boundaries and context checks. Zero suggestions is a valid result.
- Rate limits apply per account. The application must run the standard job worker. Speech uses the existing budget-checked stock provider and its HD speech rate, currently two credits per new line (up to 400 characters). Cache keys include account scope, brand, target language, style and spoken text. No external API or agent operation can submit paid speech. Reopening an approved version and requesting an existing take reuses the saved audio.
- On a failed audio generation before settlement the reservation is released. If a worker disappears while a provider call or settlement is uncertain, the recording stays locked. Reconcile the reservation, media record and provider history before manual recovery. Never retry a charge blindly.
- The offer checks compare a bounded dictionary of terms, currencies and numbers. They do not prove semantic equivalence. Human review remains necessary, especially when an offer spans multiple lines.
- The read-scope REST endpoint `GET /api/v1/localizations?brand=SLUG` and MCP tool `list_localizations` list approved version metadata only. They never return private audio or publish customer media.
- Before a production release, validate the hosted queue, Convex file storage, real translation and stock-voice quality on consented samples. Check credit policy and review multilingual content with native speakers. No automatic transcription or avatar animation is included.

## Offline verification

Run `python -m pytest -q tests/test_localization_studio.py tests/e2e/test_localization_ui.py`. The two MP4 fixtures need system FFmpeg. The browser test needs Playwright Chromium. The test suite uses simulated provider responses and never requests paid renders.
