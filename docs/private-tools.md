# Private devices in Twin Studio

Both tools ship disabled. Pilot one tenant on staging first. Use a managed, supervised host. Pairing authorizes the host to receive clear task contents in memory. It does not attest the operating system or prove who is at the keyboard.

## Server setup

1. Deploy the API, Studio assets and matching Cloudflare Worker together in staging. Use the existing atomic account control store. Check that the owner can access Twin Studio and the scheduled maintenance runner calls /ops/maintenance/run.
2. Keep the existing ADPILOT_ENCRYPTION_KEY in the server secret store. On fresh installations provision a base64-encoded random 32-byte key. Replacing a key without the existing rotation procedure can make records unreadable.
3. Require HTTPS through to the API. Disable caching and request/response body logging for private routes. Redact Authorization, cookies and pairing codes. Never put the server key on a device.
4. Set the following backend environment variable with the actual account ID. Remove either capability from the array to pilot just one.

~~~sh
export ADPILOT_PRIVATE_TOOLS='{"acct1":["voice","desktop"]}'
~~~

## Pair a device

Run from the repository root with Python 3.11. On Windows activate with .venv-device\Scripts\Activate.ps1. Only the desktop needs Chromium.

~~~sh
python -m venv .venv-device
. .venv-device/bin/activate
python -m pip install 'httpx>=0.27,<1' 'cryptography>=42' 'playwright>=1.48'
python -m playwright install chromium
~~~

As owner, open Twin Studio → Private devices. Name the device, choose Pair device and enter the single-use code at the matching terminal prompt within three minutes. Substitute your API origin and account ID. Run one command per terminal. Prepare the model below before pairing voice.

~~~sh
python -m adpilot.private_tools.device desktop https://staging.example acct1
python -m adpilot.private_tools.device voice https://staging.example acct1
~~~

Use Refresh in Studio to check the session and job status. Each kind has one active session per tenant, lasting up to one hour. The agent connects outbound and holds its credentials in memory. Tasks are signed and scoped to the tenant, device, application and expiry. If disconnected, revoke the old session and pair again.

## Desktop acceptance

Send “Prepare the Friday campaign brief” from Studio. Only the private text pad is allowed. No shell, clipboard access or injection into other applications is provided. A task allows up to 1,000 characters for 90 seconds.

- With the pad visible and focused, choose Append once. Verify exactly one insertion. Use Undo before editing to restore the previous text.
- Repeat and switch away, hide the window or wait for expiry. Verify no insertion. Revoke the device from Studio while a task is pending and repeat the check.
- Use Emergency stop. Check that a new task cannot be delivered. Close the window to discard local text. If disconnected, also revoke in Studio.
- Repeat on each supported OS and window manager before rollout. Headless checks cannot validate native focus behavior.

## Private speech worker

Use a dedicated Linux host with rootless Docker, FFmpeg with Flite and capacity for the six-CPU, 12 GiB container limit. Review the license and weights at [the Turbo repository](https://huggingface.co/ResembleAI/chatterbox-turbo). Set MODEL_REVISION to the approved 40-character commit. Use a new empty directory and fresh volume for each provisioning. Keep model assets outside the checkout.

~~~sh
docker build -t adpilot-voice:v1 -f deploy/private/Dockerfile .
python -m pip install huggingface_hub
MODEL_DIR="$(mktemp -d)"
python deploy/private/provision.py "${MODEL_REVISION:?Set the reviewed model commit}" "$MODEL_DIR"
docker volume create adpilot-turbo
docker run --rm --network=none --user 0:0 --entrypoint /bin/sh \
  -v "$MODEL_DIR:/source:ro" -v adpilot-turbo:/models adpilot-voice:v1 \
  -c 'cp -R /source/. /models/ && chmod -R a+rX /models'
python -m deploy.private.smoke
~~~

Listen to synthetic-staging.wav. Verify intelligibility, the spoken synthetic disclosure and the complete script. Move the file before repeating. The test refuses to overwrite it. If inference fails, check model revision, volume permissions, available memory and image tag. If Flite is missing, use a build of FFmpeg with the flite filter. Keep the pilot disabled until the real model passes. Inference uses a disposable, network-disabled container with read-only model access and no hosted synthesis fallback.

1. With the speaker's permission, verify an English recording in Twin Studio after enabling the pilot. Renew older recordings when prompted. Existing enrollment may use hosted transcription and stores source media under the Twin policy. Spoken-code verification alone cannot establish identity or legal authorization.
2. Pair the voice worker. Select the verified Twin, confirm authorization and choose internal-review or campaign-narration for 1–60 minutes within the session lifetime.
3. Send “Join us on Friday for a preview of the new collection.” Use at most 110 English characters. Refresh and play the labeled result. Expect mono 16 kHz WAV up to 12 seconds including “Synthetic voice.” Shorten overlong scripts. Nothing is automatically published.
4. Repeat and revoke consent during synthesis. Verify no audio is retrievable, including by the prior URL. Check the metadata history. Repeat after successful playback, on Twin voice removal and on device revocation. Test a second tenant for isolation. A previously captured copy cannot be recalled.

## Operations and rollback

Job text, private references and results are encrypted in storage. The worker receives a task-scoped encrypted reference. Voice results expire at the earliest of ten minutes, grant expiry and session expiry. Check maintenance and server time if expired records persist. Audit history is bounded to 80 metadata events. Export only approved metadata if longer retention is required.

Revoke grants and sessions in Studio, stop agents and set the tenant array to [] while scheduled cleanup drains expired data. Verify delivery is denied and cleanup has run before removing the tenant key. Withdrawing private consent leaves the original Twin and source media under their existing retention policy. Use Twin deletion for removal. Retire model volumes and staging samples per host policy.

## Regression checks

With the repository test dependencies and Chromium installed, run from the project root.

~~~sh
python -m pytest -q tests/test_private_tools.py tests/e2e/test_private_tools_ui.py tests/test_route_authorization.py tests/test_twin_studio.py
bash tests/worker/run.sh
python scripts/check_js.py
python scripts/check_lock.py
~~~

Automated tests use controlled speech providers. Keep the real model smoke test, live staging revocation test and supervised OS checks as separate release gates.
