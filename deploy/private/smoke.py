"""Private worker staging test using only generated Flite speech, never a customer recording."""

import io
import subprocess
import wave
from pathlib import Path
from adpilot.private_tools.device import synthesize


def fixture():
    phrase = (
        "This is an artificial test recording for the private studio. "
        "We are measuring the sound of an example sentence on this computer. "
        "The workshop begins this afternoon and the next session starts tomorrow."
    )
    return subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "flite=text=" + phrase,
            "-ac",
            "1",
            "-ar",
            "24000",
            "-t",
            "12",
            "-f",
            "mp3",
            "pipe:1",
        ],
        check=True,
        capture_output=True,
        timeout=30,
    ).stdout


def main():
    result = synthesize(
        "This is an offline quality check.",
        fixture(),
        lambda: True,
        synthetic_diagnostics=True,
    )
    if not result:
        raise SystemExit(
            "Private inference failed. Check image, model volume and CPU limits."
        )
    with wave.open(io.BytesIO(result), "rb") as audio:
        if not (
            audio.getframerate() == 16000
            and audio.getsampwidth() == 2
            and audio.getnchannels() == 1
            and 3200 <= audio.getnframes() <= 192000
        ):
            raise SystemExit("Unexpected output contract")
        import struct

        samples = list(
            struct.unpack(
                "<%dh" % audio.getnframes(), audio.readframes(audio.getnframes())
            )
        )
        if max(samples) - min(samples) < 256:
            raise SystemExit("Synthetic output is silent")
        print(f"Generated {len(samples) / 16000:.2f} seconds of non-silent speech")
    with Path("synthetic-staging.wav").open("xb") as f:
        f.write(result)
    print(
        "Listen to synthetic-staging.wav and verify the spoken disclosure and script."
    )


if __name__ == "__main__":
    main()
