# ADDIS AI Skill Library 1.0

Open Brand Memory. Enter one claim per line. Complete each source reference, exact product name, optional market and last valid UTC day. Save. The source reference is a human attestation. Review the underlying document before entering it. The system never fetches a reference URL or treats a text match as proof of truth.

Brand-wide drafts and the generic generation prompt only use claims without a product. Bind existing product claims to their exact catalogue name before generating product drafts. A rename requires rebinding. Missing references, common placeholders, expired or out-of-scope records stay in memory and are omitted. Scope is per account, brand, revision and exact product name. Draft review uses a digest of that name. Editing claim text clears its evidence fields. If multiple claims have identical wording, check their scopes before saving.

Under Tool workspace run claim-audit with one exact sentence per line. Examine the returned evidence array. Drafts created before this change need regeneration before assisted publication. Preview and confirmation both recheck the evidence snapshot. Manually entered posts and already queued jobs are outside this check.

In the Agent panel choose Audience and supply a script with optional timestamps. Ask for the first confusing line and an experiment. Responses are simulated hypotheses. Use Competitors after a radar scan and supply dated observations for change analysis. Existing workspace permissions and metering apply. No new background work.

Run python -m pytest tests/test_addis_skills.py tests/test_intelligence_workspace.py tests/test_intelligence_studio_ext.py tests/test_agent_skills.py before release. When rolling back, keep the extended claim schema and editor until existing records have been migrated. An older reader with strict validation may discard the entire profile.

## Local demonstration clips

Use the AdPilot package on a workstation with Python 3.10+, FFmpeg with libx264 and ffprobe. Use authorised synthetic screen recordings and local caption files. No provider, external URL, network service or account credential is needed.

```sh
python -m adpilot.demo_clips find "contact nou" recordings/*.srt
python -m adpilot.demo_clips render walkthrough.mp4 plan.json draft.mp4
```

Search matches all words in one subtitle cue, ignoring case and accents. SRT and VTT with hours are supported. Output is one JSON record per hit with the file, timestamps in milliseconds and the subtitle. This is text search and cannot locate uncaptioned visual subjects.

Example plan for a recording at least six seconds long and 640 pixels wide.

```json
{"clips":[[3000,6000],[0,2000]],"masks":[[0,0,640,48]]}
```

Clips play in listed order. Supply every fixed mask in source pixels as left, top, width, height. An empty masks list deliberately leaves the picture visible. The renderer drops audio, subtitle tracks and source metadata and exports a new silent H.264 MP4. Use a disk that supports hard links. The tool does not detect sensitive content or track motion. Review the entire result locally before sharing. Add narration in Studio only after review.
