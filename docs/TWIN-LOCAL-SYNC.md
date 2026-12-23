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
