"""One tenant per pull agent. Keep this process on a dedicated rootless Docker host."""

import json
import os
from pathlib import Path
import secrets
import subprocess
import time
from urllib.parse import urlsplit
import httpx


def execute(document, active, *, synthetic_diagnostics=False):
    name = "adpilot-" + secrets.token_hex(12)
    cmd = [
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--name",
        name,
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--memory=1g",
        "--pids-limit=180",
        "--cpus=1",
        "--shm-size=256m",
        "--tmpfs=/tmp:rw,nosuid,nodev,size=256m,mode=1777",
        "-i",
        "adpilot-browser:v1",
    ]
    profile = os.getenv("ADPILOT_BROWSER_SECCOMP", "")
    if profile:
        if not Path(profile).is_absolute() or not Path(profile).is_file():
            raise ValueError("invalid worker seccomp path")
        cmd.insert(3, "--security-opt=seccomp=" + profile)
    if not active():
        return None
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=None if synthetic_diagnostics else subprocess.DEVNULL,
    )
    try:
        until = time.monotonic() + 35
        payload = document.encode()
        while time.monotonic() < until:
            try:
                output, _ = proc.communicate(payload, timeout=1)
                if proc.returncode or len(output) > 2048:
                    return None
                return json.loads(output)
            except subprocess.TimeoutExpired:
                payload = None
                if not active():
                    return None
        return None
    finally:
        if proc.poll() is None:
            try:
                subprocess.run(
                    ["docker", "rm", "-f", name],
                    timeout=5,
                    capture_output=True,
                    check=True,
                )
            finally:
                proc.kill()
                proc.wait()


def once(client):
    data = client.post("claim", timeout=22).raise_for_status().json()
    lease = data["job"]
    if not lease:
        return False

    def active():
        response = client.post("check", json=lease, timeout=3)
        if response.status_code != 200:
            return False
        body = response.json()
        return isinstance(body, dict) and body.get("active") is True

    try:
        checks = execute(data["html"], active)
    except (ValueError, OSError, subprocess.SubprocessError, httpx.HTTPError):
        checks = None
    res = client.post("finish", json={**lease, "checks": checks})
    if res.status_code != 409:
        res.raise_for_status()
    return True


def main():
    base = os.environ["ADPILOT_URL"].rstrip("/")
    url = urlsplit(base)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username
        or url.path
        or url.query
        or url.fragment
    ):
        raise SystemExit("Set the HTTPS API origin")
    headers = {
        "X-Web-Account": os.environ["ADPILOT_WORKER_ACCOUNT"],
        "X-Web-Token": os.environ["ADPILOT_WORKER_TOKEN"],
    }
    if os.environ.get("ADPILOT_STAGING_ACCESS"):
        from adpilot.staging_access import staging_headers
        headers.update(staging_headers(base))
    with httpx.Client(
        base_url=base + "/web-worker/",
        headers=headers,
        follow_redirects=False,
        trust_env=False,
    ) as client:
        while True:
            try:
                if not once(client):
                    time.sleep(4)
            except (httpx.HTTPError, ValueError, KeyError):
                print("Worker API unavailable or lease changed", flush=True)
                time.sleep(8)


if __name__ == "__main__":
    main()
