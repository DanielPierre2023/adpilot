"""Offline batch rehearsal. Synthetic inputs, mocked inference and no secrets."""
import os
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
import wave
from PIL import Image

from scripts import ro_pairs, ro_exchange as ex
from adpilot.providers import video_router as vr


def main():
    root = Path(os.environ["RUNNER_TEMP"]) / "simulated"
    root.mkdir(mode=0o700)
    ex.init(root)
    folder = root / "inputs"
    folder.mkdir()
    with wave.open(str(folder / ex.NAMES[-1]), "wb") as w:
        w.setparams((1, 2, 24000, 80400, "NONE", "PCM"))
        w.writeframes(bytes(160800))
    for i, name in enumerate(ex.NAMES[:-1]):
        Image.new("RGB", (1536, 2048), (0, 40 * i, 0)).save(folder / name, lossless=True)
    records, quotes = [], []

    def mock(method, url, *, json_body=None, **kw):
        if url.endswith("/model/price"):
            quotes.append(json_body)
            data = dict(currency="USD", model_id=json_body["model_id"], price=0.06, discounted_price=0.06)
        elif method == 'POST':
            assert len(quotes) == 4
            assert url.endswith('/wavespeed-ai/infinitetalk-fast')
            records.append((url, json_body))
            data = {"id": "mockedtest" + str(len(records))}
        elif url.endswith('/balance'):
            data = {"balance": "6.00"}
        else:
            assert url.endswith('/result')
            data = {"status": "completed", "outputs": ["https://unit.invalid/movie"]}
        return 200, {"code": 200, "data": data}

    with (patch.object(vr, "_http_bytes", side_effect=AssertionError), patch.object(vr, "_http", mock),
          patch.object(ro_pairs, 'fetch_media', side_effect=lambda *a, **k: b'0000ftyp' + os.urandom(2000000))):
        matched = [f"https://unit.invalid/{i}" for i in [2,3,4,5,1]]
        scenes = [{"text":"Bună dimineața! Mă plimb prin Micro 3.", "lookId":stem,
                   "render":{"framing":{"imageId":stem, "mode":mode}}} for stem, mode in ro_pairs._LOOKS]
        report = ro_pairs.run(folder, root / 'outputs', 'mocked', matched=matched, directions=scenes, seconds=4, before=Decimal(6), speech_reserve=Decimal('0'))
    assert report["state"] == "complete" and len(records) == 4
    assert len(quotes) == 4
    assert {body["audio"] for _, body in records} == {"https://unit.invalid/1"}
    for i in range(2, 6):
        pair = [(u,b) for u,b in records if b['image'] == 'https://unit.invalid/' + str(i)]
        expected = 1
        assert len(pair) == expected and len({u for u,b in pair}) == expected
        assert len({b["prompt"] for u,b in pair}) == expected
        for u,body in pair:
            assert len(body['prompt'])<=1000 and 'Romanian' in body['prompt']
            assert set(body) == {"prompt","image","audio"}
    assert len({b['prompt'] for _,b in records}) == 4
    print("Mocked batch complete, separate directions and shared audio verified.")
    ex.collect(root)


if __name__ == "__main__":
    main()
