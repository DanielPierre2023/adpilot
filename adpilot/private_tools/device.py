"""Outbound-only device agent. No local network listener or credential file."""

import argparse
import getpass
import json
import os
from pathlib import Path
import secrets
import subprocess
import time
from urllib.parse import urlsplit
import httpx
from .protocol import APPS, verify, encode, unwrap


class Client:
    def __init__(self, api, account, kind, code):
        u = urlsplit(api)
        if (
            u.scheme != "https"
            or not u.hostname
            or u.username is not None
            or u.query
            or u.fragment
            or u.path not in ("", "/")
        ):
            raise ValueError("use the HTTPS origin of the API")
        from ..staging_access import staging_headers
        self.http = httpx.Client(
            headers=staging_headers(api.rstrip("/")),
            base_url=api.rstrip("/") + "/private-device/",
            timeout=8,
            follow_redirects=False,
            trust_env=False,
        )
        self.session = self.post("enroll", account=account, kind=kind, code=code)
        if self.session["kind"] != kind or self.session["account"] != account:
            raise ValueError("enrollment mismatch")
        self.http.headers.update(
            {
                "Authorization": "Bearer " + self.session["token"],
                "X-Device-Account": account,
                "X-Device-Kind": kind,
            }
        )
        self.seen = set()

    def post(self, path, **body):
        return self.http.post(path, json=body).raise_for_status().json()

    def poll(self):
        message = self.post("poll")
        if message.get("task") is None:
            return None
        task = verify(self.session, message, "claimed")
        if task["job"] in self.seen:
            raise ValueError("replay")
        self.seen.add(task["job"])
        return task

    def authorize(self, task):
        signed = self.post("approve", job=task["job"])
        approved = verify(self.session, signed, "approved")
        ref = approved.pop("reference", None)
        if approved != {**task, "phase": "approved"}:
            raise ValueError("changed task")
        if task["kind"] == "voice":
            return unwrap(self.session["token"], task["job"], ref)
        if ref is not None:
            raise ValueError("unexpected reference")

    def active(self, task):
        return (
            task["expires"] > time.time()
            and self.post("check", job=task["job"])["active"] is True
        )

    def finish(self, task, status, audio=None):
        self.post("finish", job=task["job"], status=status, audio=audio)

    def stop(self):
        if self.http.is_closed:
            return
        try:
            self.post("stop")
        except httpx.HTTPError:
            pass
        finally:
            self.http.close()


def synthesize(text, ref, active, *, synthetic_diagnostics=False):
    """No network, host mounts or API keys in the one-job inference process."""
    name = "private-voice-" + secrets.token_hex(10)
    cmd = [
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--name",
        name,
        "--network=none",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--read-only",
        "--pids-limit=180",
        "--memory=12g",
        f"--cpus={min(6, os.cpu_count() or 1)}",
        "--tmpfs=/tmp:rw,nosuid,nodev,size=1g,mode=1777",
        "--mount=type=volume,source=adpilot-turbo,target=/models,readonly,volume-nocopy",
        "-i",
        "adpilot-voice:v1",
    ]
    if not active():
        return None
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=None if synthetic_diagnostics else subprocess.DEVNULL,
    )
    try:
        until = time.monotonic() + 480
        request = json.dumps({"text": text, "audio": encode(ref)}).encode()
        while time.monotonic() < until:
            try:
                raw, _ = proc.communicate(request, timeout=2)
                if (
                    proc.returncode
                    or not 6400 < len(raw) < 385000
                    or not raw.startswith(b"RIFF")
                ):
                    return None
                return raw
            except subprocess.TimeoutExpired:
                request = None
                if not active():
                    return None
        return None
    finally:
        if proc.poll() is None:
            try:
                subprocess.run(
                    ["docker", "rm", "-f", name],
                    timeout=6,
                    check=True,
                    capture_output=True,
                )
            finally:
                proc.kill()
                proc.wait()


def voice_once(client, engine=synthesize):
    job = client.poll()
    if not job:
        return False
    if job["kind"] != "voice":
        raise ValueError("wrong worker")
    try:
        reference = client.authorize(job)
        audio = engine(job["text"], reference, lambda: client.active(job))
        if not client.active(job):
            return True
        client.finish(
            job, "completed" if audio else "failed", encode(audio) if audio else None
        )
    except (OSError, ValueError, subprocess.SubprocessError):
        client.finish(job, "failed")
    return True


def desktop(page, client):
    page.context.route("**/*", lambda route: route.abort())
    page.set_content(Path(__file__).with_name("pad.html").read_text(encoding="utf-8"))
    task = None
    next_poll = 0
    page.on("popup", lambda popup: popup.close())
    page.on(
        "framenavigated",
        lambda frame: page.close() if frame == page.main_frame else None,
    )
    while not page.is_closed() and page.url == "about:blank":
        command = page.evaluate("window.pad.take()")
        if command == "stop":
            break
        if task:
            if command == "decline" or task["expires"] <= time.time():
                if time.time() < task["expires"]:
                    client.finish(task, "declined")
                page.evaluate("window.pad.clear('Cancelled')")
                task = None
            elif command == "accept":
                client.authorize(task)
                if client.active(task):
                    ok = page.evaluate("job=>window.pad.apply(job)", task)
                    client.finish(task, "completed" if ok else "declined")
                else:
                    page.evaluate("window.pad.clear('Withdrawn')")
                task = None
            elif time.monotonic() >= next_poll:
                if not client.active(task):
                    page.evaluate("window.pad.clear('Withdrawn')")
                    task = None
                next_poll = time.monotonic() + 2
        elif time.monotonic() >= next_poll and page.evaluate("document.hasFocus()"):
            task = client.poll()
            if task:
                page.evaluate("job=>window.pad.preview(job)", task)
            next_poll = time.monotonic() + 2
        page.wait_for_timeout(120)


def run_pad(client):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=False, chromium_sandbox=True)
        try:
            ctx = browser.new_context(
                service_workers="block",
                accept_downloads=False,
                viewport={"width": 740, "height": 680},
            )
            page = ctx.new_page()
            try:
                desktop(page, client)
            except (httpx.HTTPError, ValueError):
                if not page.is_closed():
                    page.evaluate(
                        "window.pad.clear('Disconnected. Close this window and pair again.')"
                    )
            finally:
                client.stop()
            # Preserve the local scratch text and Undo after a stop or revocation.
            if not page.is_closed():
                page.wait_for_event("close", timeout=0)
        finally:
            browser.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=APPS)
    parser.add_argument("origin")
    parser.add_argument("account")
    args = parser.parse_args()
    client = Client(
        args.origin,
        args.account,
        args.kind,
        getpass.getpass("One-time pairing code: ").strip(),
    )
    try:
        if args.kind == "desktop":
            run_pad(client)
        else:
            print("Private worker paired. Press Ctrl+C to stop.")
            while True:
                if not voice_once(client):
                    time.sleep(3)
    except KeyboardInterrupt:
        pass
    finally:
        client.stop()


if __name__ == "__main__":
    main()
