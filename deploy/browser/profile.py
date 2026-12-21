"""Prepare the pinned Playwright profile for a non-root, zero-capability worker."""

import hashlib
import json
from pathlib import Path
import sys

DIGEST = "cc3e61cabda6bbc1e53e54d27ba4d55a9d3be829b6dd1a596f4a7b31b1cc7849"


def prepare(raw):
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("unexpected Playwright seccomp profile")
    profile = json.loads(raw)
    # The upstream Docker filter checks the parent container's capability set
    # at launch. Our parent has none. Let the kernel check chroot permission
    # inside Chromium's nested user namespace when the zygote isolates itself.
    # This does not grant CAP_SYS_CHROOT to the container.
    profile["syscalls"].append({"names": ["chroot"], "action": "SCMP_ACT_ALLOW"})
    # Preserve the denial of clone3 using the Docker-compatible unavailable
    # response so libc can use the profile's existing clone rules.
    profile["syscalls"].append(
        {"names": ["clone3"], "action": "SCMP_ACT_ERRNO", "errnoRet": 38}
    )
    return profile


if __name__ == "__main__":
    src, dest = map(Path, sys.argv[1:])
    data = prepare(src.read_bytes())
    with dest.open("x", encoding="utf-8") as out:
        json.dump(data, out)
