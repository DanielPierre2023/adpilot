"""One private CPU inference per networkless container, audio over anonymous pipes."""

from contextlib import redirect_stdout
import io
import json
import sys
import wave
import base64


def generate(text, reference):
    from chatterbox.tts_turbo import ChatterboxTurboTTS
    import torch
    import torchaudio

    model = ChatterboxTurboTTS.from_local("/models", "cpu")
    with torch.inference_mode():
        wav = model.generate(
            "Synthetic voice. " + text, audio_prompt_path=io.BytesIO(reference)
        )
        pcm = torchaudio.functional.resample(wav, model.sr, 16000).reshape(-1)
        if not 3200 <= pcm.numel() <= 192000 or not torch.isfinite(pcm).all():
            raise ValueError("invalid or overlong waveform")
        raw = pcm.clamp(-1, 1).mul(32767).short().numpy().astype("<i2").tobytes()
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        w.writeframes(raw)
    return out.getvalue()


def run(data):
    from ..video.tts import synth_timed

    ref = base64.b64decode(data["audio"], validate=True)
    text = data["text"]
    if not ref or len(ref) > 4000000 or not 1 <= len(text) <= 110 or not text.strip():
        raise ValueError()
    return synth_timed(
        text,
        voice="consented",
        language="en",
        source="private",
        private_engine=lambda line: generate(line, ref),
    )[0]


if __name__ == "__main__":
    with redirect_stdout(sys.stderr):
        result = run(json.loads(sys.stdin.buffer.read(5500000)))
    sys.stdout.buffer.write(result)
