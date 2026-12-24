# Offline Twin Studio speech retargeting lab

This branch is experimental. It does not register a provider, enable a model for customers, send media to the network or change billing. Use only a trusted, authorized recording and narration from the same owner. Keep recordings and output outside Git. Do not expose this command to customer uploads.

## Reproduce a short take

Use Python with NumPy and an FFmpeg executable with libx264. Supply 9 by 16 footage with a visible frontal face and centered, closed lips in the first frame. The first file needs the original synchronized speech. The second file supplies only the new audio. Select spans by zero-based start and count at 30 frames per second, between 15 and 300 frames. Give the lip center and distance between mouth corners in pixels after scaling to 540 by 960.

```sh
python -m scripts.twin_sync_lab take.mp4 target.wav /tmp/local-preview.mp4 \
  --mouth 284 347 49 --source-span 0 96 --target-span 0 108
python -m unittest discover -s tests -p test_twin_local_sync.py
```

The square preview crops the presenter region, excluding the previous caption band in the QA layout. Use clean footage for other layouts. The output includes a JSON trace of source frame choices on stdout. The tool refuses overwrite. It is not a still-image animator.

## Method and acceptance

Track the upper face independently of the lips. Compute log spectral bands and speech energy with neighboring frames. Select a sequence of recorded mouth regions using dynamic programming, penalizing blurry patches and abrupt visual transitions. Use the neutral pose in silence. Composite the chosen units with edge feathering and local color matching onto the original motion in order. This can only reproduce mouth shapes that exist in the enrollment footage.

Compare using a different sentence from enrollment. Render a Premium clip for each look and supply its exact narration to the local path. Compare the same interval on both sides. Check audio correlation after encoding, lip closures on Romanian m, b and p, pauses, teeth, blur, visible seams and drift, including head turns. Never infer lip accuracy from soundtrack alignment. Never treat a single avatar as coverage for several looks.

Hold production until repeated independent visual checks pass, tracking handles pose changes, the full-length renderer preserves the original composition and caption timeline, and account-scoped consent, deletion, resource limits and isolation are tested in staging. Rejection must not initiate paid fallback.

## Romanian paired trial

Five short looks of one authorized presenter, one Romanian sentence, 527 frames at 30 fps. The four-scene master was split at frames 105, 204 and 311. The fifth look used a separate 108-frame master. Each test used the corresponding OmniHuman 2.0 export's exact narration. The local renderer used earlier footage with a different sentence. A frontal take replaced a rejected head turn. The comparison shows the original captions for context only.

| Look | Frames | Source jumps before | After |
| --- | ---: | ---: | ---: |
| Newsroom | 105 | 26 | 17 |
| Café | 99 | 21 | 14 |
| Navy suit | 107 | 26 | 16 |
| Portrait | 108 | 22 | 17 |
| Podcast | 108 | 22 | 16 |

Count absolute differences greater than two between adjacent donor indices within each clip. The counts measure sequence continuity only. Cross-correlation of decoded mono 16 kHz audio peaked at zero lag in all five pairs. Neither measure establishes phoneme accuracy. In sampled frames, lip closure and rounding differed around the second phrase. The wide shot also lacked detail. Different original footage limits sharpness comparisons. No independent pronunciation or word alignment score was obtained. Keep this experiment offline. Test on held-out speakers, phrases and longer clips before considering release.

## Transcript-assisted Romanian trial

Append `--romanian-text "Bună dimineața! Mă plimb prin Micro 3."` only when those words match the selected narration. The script must cover precisely one target span. The engine estimates word starts from the waveform, then looks for low-frequency voicing on initial m or for a quiet interval and a release on initial p and b. It allows a short contact only with matching acoustic evidence. The first frame of the enrollment take must have closed lips. Candidate contact frames must resemble its lip region. The JSON field `closure_frames` lists zero-based estimated contact frames. Without a transcript or detected cues, the prior acoustic path remains available unchanged.

This is a heuristic for initial consonants. It cannot recognize a mismatched transcript, handle all internal consonants, or verify pronunciation. A wrong estimate can suppress a vowel. Use the same input files, anchors and spans with and without the argument for comparison. No reference video frames or subtitles inform selection.

On the same five short tests, 22 estimated contacts covered 44 frames. Large source jumps changed from 80 to 73 and consecutive uses of the same source frame from 183 to 154, including silence. Repeating a frame can be appropriate in silence. Neither count is a measure of correct lip closure. All five re-encoded audio tracks retained zero measured lag. These are development results on one sentence and one person. Held-out validation remains necessary.

A second 7.7-second Romanian excerpt exposed missed voiced closures. A narrow fallback for b accepts two consecutive low-energy frames before a strong release. Estimated contact coverage on that excerpt increased from two to three of five eligible word starts. The excerpt informed this change and should no longer count as held-out validation. No phonetic ground truth was available. Do not equate cue counts with correct timing.

## Short stop releases

When the 30 fps detector cannot place an initial b or p, inspect 10 ms audio blocks around the estimated onset. For b, require a low-frequency valley and a strong sustained rise. For p, require a quiet gap before the release. Reject multiple candidates, overlap with an earlier cue, and candidates too far into the preceding word. This step changes mouth selection only. It never shifts the soundtrack or rewrites caption timestamps.

On the 7.7-second development excerpt, this added a candidate for “binevoit” (four of five eligible starts). “Pășească” remained unresolved. On a separate 6.4-second passage from the same recording, one of two starts received a cue. All five looks share each narration and therefore share the same estimated times. The independent sample size is the number of passages, not the number of video renders. These are counts of proposed cues, not measured phonetic accuracy.

## Experimental Romanian phone alignment

Add `--phones` alongside `--romanian-text` to run a separate offline experiment. The default path is unchanged. The transcript must match one 0.5 to 10 second take. Spell out numbers other than 3 and avoid abbreviations and hyphens. The lab rejects unsupported tokens. The JSON phone trace gives the zero-based word index, estimated sound, start (inclusive), end (exclusive) in 10 ms ticks and an acoustic support flag. The flag is a heuristic, not a calibrated probability.

The experiment uses approximate Romanian spelling rules, soft word anchors and a dynamic program over acoustic evidence and sound durations. It includes internal consonants. Only supported b, p and m segments request contact. Soft vowel targets favor recorded mouth regions with more opening for a/ă and narrower openings for o/u. The selector uses darkness as a proxy for the mouth cavity. It has no anatomical landmark model. Lighting and dental appearance can confound it. No provider captions, reference mouth frames or network services are used to estimate timings.

The model cannot verify that text matches the recording, distinguish all Romanian sound combinations or infer missing shapes. Review inserted closures, vowel shapes, head motion and blur against independent human annotations before any rollout. Keep comparative media private and separate from source control.

### Relaxing through short pauses

In phone mode only, a drop in energy after speech can now relax the mouth over up to ten frames. This requires at least three stronger frames within the next second. A supported contact immediately interrupts relaxation. The search also discourages closing one frame before a contact, and penalizes sudden changes in the estimated opening. Without measurable contrast the fallback uses motion relative to the neutral pose. Neither the soundtrack nor the caption clock changes.

For comparison use the same donor, anchor, transcript and audio span on both revisions. Check the end of “dimineața” separately from the contact at “Mă”. Review quiet intervals at the end of the clip and look for held poses. Include closed-reference frames as well as open ones. Dark area is affected by lighting, teeth, shadows and tracking. A lower mismatch count on frames marked open does not establish improved phonetic accuracy.

## Native crop and motion experiment

Run from the repository root with the same authorized local inputs as above.

```python
from adpilot.twin.local_sync import Anchor
from scripts.twin_native_lab import render
from scripts.twin_quality import compare

anchor = Anchor(284, 347, 49)
span = (0, 108)
render("take.mp4", "reference.mp4", "trial.mp4", anchor, (0, 96), span,
       "Bună dimineața! Mă plimb prin Micro 3.", progress=print)
print(compare("reference.mp4", span, "trial.mp4", anchor))
```

The input take must be a different utterance. Use a single authorized owner and a private temporary directory. Allow up to 1.1 GB of temporary storage per job. The tracker sees a proxy. The encoder reads the original 1080 square crop, retaining native detail outside the mouth before compression. Tracking and selection run on CPU. A per-take temporal neural network predicts only dark mouth area and visible teeth. It cannot generate teeth, expressions or missing facial texture. Set neural=False for the control. Temporary files are cleaned on exceptions and the final link refuses overwrite. No server job, vendor fallback or GPU allocation is created.

For independently sourced, frame-aligned Romanian character emissions pass ctc=(logits, alphabet) with blank first and | between words. ro_ctc.words returns the matching caption timeline. The decoder rejects unsupported characters or missing acoustic evidence. No recognizer weights are bundled. Without emissions, phone guidance uses the prior estimated timings. Verify final encoded captions separately.

### Results and deployment hold

Paired test with distinct source speech and matching target PCM, 527 frames across five looks. Upper-face vertical second-difference energy divided by the corresponding OmniHuman crop was 0.188 news, 0.212 café, 0.321 suit, 0.176 portrait and 0.224 podcast. Transport offsets were zero samples. Edge energy depends on lighting and pose and is not a perceptual percentage. Contact sheets showed missing tooth detail and premature closures. Dark-area thresholding misclassified open mouths on the reference itself. Do not infer audiovisual error from either signal.

Use scripts.twin_quality.missing for coverage and blockers for preliminary screening. Save evidence outside Git. Each model/look pair needs an actual result with the same narration and a distinct enrollment take. Review pronunciation and articulation frame by frame, report absolute errors in ms, and record independent blind votes. Review deployment rights, isolation, deletion, full-length reliability, hosted staging and measured cost separately. This offline screen has no deploy authority. Never serve the experimental output automatically.
