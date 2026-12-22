"""Build-time only. Pin the reviewed Turbo revision and omit stock voices."""

import argparse
import re
from pathlib import Path
from huggingface_hub import snapshot_download


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("revision")
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.revision):
        parser.error("pass an exact reviewed model commit")
    if args.dest.exists() and any(args.dest.iterdir()):
        parser.error("use an empty directory")
    weights = [
        "ve.safetensors",
        "t3_turbo_v1.safetensors",
        "s3gen_meanflow.safetensors",
    ]
    snapshot_download(
        repo_id="ResembleAI/chatterbox-turbo",
        revision=args.revision,
        local_dir=str(args.dest),
        allow_patterns=weights + ["*.json", "*.txt", "*.model"],
    )
    if any(not (args.dest / name).is_file() for name in weights):
        raise SystemExit("incomplete model")
    (args.dest / "REVISION").write_text(args.revision)


if __name__ == "__main__":
    main()
