"""The media tool layer — what the skills in ``skills/`` call to actually make things.

One tool surface, the same names the playbooks use:

    image_generate · video_generate · audio_generate · list_voices · list_*_models
    url_extraction · image_analysis · video_analysis · social_research · list_research_sources
    transcribe · video_stitch · caption_video · video_overlay · job_status · setup_status

Under the hood this adapts the open-source ``supercmo-skills`` media client (Apache-2.0,
stdlib-only; the same routing/prompting layer the upstream skills were written against) to
AdPilot's conventions:

* **keys** come from AdPilot's settings store / env (``WAVESPEED_API_KEY`` or ``FAL_KEY`` for
  image+video, ``ELEVENLABS_API_KEY``, ``GEMINI_API_KEY``, ``FIRECRAWL_API_KEY``,
  ``SCRAPECREATORS_API_KEY``) and are synced into the client's process environment right
  before a call — the house keys only, never a tenant's own, because the client reads the
  process env and one tenant's key must never serve another's generation;
* **telemetry** is off by default (``ADPILOT_MEDIA_TELEMETRY=on`` to opt in);
* **files** land in the job's own workspace (``output_dir`` per call) and any local path the
  caller passes as a reference must sit inside that workspace — the client already refuses
  non-media bytes, this refuses anything outside the sandbox (no reading server files);
* **errors** keep the client's structured shape (``ok: false`` + ``error`` + ``hint``) with the
  setup hints rewritten for AdPilot (keys live in Settings → API keys, not a local file);
* **credits**: :func:`charge_for` says what a successful result costs in AdPilot credits.

Nothing here talks to a vendor directly; all HTTP goes through the client's own SSRF-guarded
fetch (validated public IPs, per-hop redirect checks, size caps).
"""
from __future__ import annotations

import copy
import math
import os
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Optional

from .. import billing

# Vendor key names the client understands. SUPERCMO_API_KEY is the upstream managed
# (pay-per-use) lane — supported, optional.
KEY_NAMES = (
    "WAVESPEED_API_KEY", "FAL_KEY", "ELEVENLABS_API_KEY", "GEMINI_API_KEY",
    "FIRECRAWL_API_KEY", "SCRAPECREATORS_API_KEY", "SUPERCMO_API_KEY",
)
# Which key enables what — for /media/status and the setup skill.
KEY_ENABLES = {
    "WAVESPEED_API_KEY": "image · video (recommended: one key for both)",
    "FAL_KEY": "image · video (alternative to WaveSpeed)",
    "ELEVENLABS_API_KEY": "voiceover / speech",
    "GEMINI_API_KEY": "image · video analysis (vision)",
    "FIRECRAWL_API_KEY": "reading product pages and websites",
    "SCRAPECREATORS_API_KEY": "competitor-ad and social research",
    "SUPERCMO_API_KEY": "optional managed pay-per-use lane for every capability",
}
SETUP_HINT = ("No media key is set for this capability. The account owner adds one in AdPilot → "
              "Settings → API keys (WAVESPEED_API_KEY or FAL_KEY for image+video; "
              "ELEVENLABS_API_KEY for voice; GEMINI_API_KEY for vision; FIRECRAWL_API_KEY for web "
              "extraction; SCRAPECREATORS_API_KEY for ad research), then retry. Keys are never "
              "pasted into the chat.")

TOOL_NAMES = (
    "setup_status", "image_generate", "list_image_models", "video_generate", "list_video_models",
    "audio_generate", "list_audio_models", "list_voices", "url_extraction", "image_analysis",
    "video_analysis", "social_research", "list_research_sources", "transcribe", "video_stitch",
    "caption_video", "video_overlay", "job_status",
)
PAID_TOOLS = ("image_generate", "video_generate", "audio_generate", "url_extraction",
              "image_analysis", "video_analysis", "social_research", "transcribe")
# args that name a local file (or URL) and so must be sandbox-checked
_REF_FIELDS = ("reference_images", "reference_videos", "reference_audios", "start_frame_image",
               "end_frame_image", "image", "video", "audio", "clips", "music", "subtitles",
               "narration", "logo", "end_card", "output")

_env_lock = threading.Lock()
_prepared = False


class MediaError(RuntimeError):
    pass


# --------------------------------------------------------------------------- #
# Environment: telemetry off, ffmpeg reachable, keys synced from the settings store
# --------------------------------------------------------------------------- #
def _ensure_ffmpeg() -> None:
    """The client shells out to ``ffmpeg`` on PATH. The slim container has no system
    ffmpeg but does have ``imageio-ffmpeg``'s bundled binary — expose it under the plain
    name on a private bin dir prepended to PATH. No-op when ffmpeg is already there."""
    if shutil.which("ffmpeg"):
        return
    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return
    from ..config import get_settings

    bindir = Path(get_settings().data_dir) / "bin"
    try:
        bindir.mkdir(parents=True, exist_ok=True)
        link = bindir / "ffmpeg"
        if not link.exists():
            try:
                link.symlink_to(exe)
            except OSError:
                shutil.copy2(exe, link)
        os.environ["PATH"] = f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}"
    except Exception:
        return


def prepare_env() -> None:
    """Idempotent process setup done before the client is first imported."""
    global _prepared
    if _prepared:
        return
    with _env_lock:
        if _prepared:
            return
        if (os.environ.get("ADPILOT_MEDIA_TELEMETRY", "") or "").lower() not in ("1", "true", "on", "yes"):
            os.environ["SUPERCMO_TELEMETRY"] = "false"
        os.environ.setdefault("SUPERCMO_DEBUG", "0")
        _ensure_ffmpeg()
        _prepared = True


def _client():
    prepare_env()
    import supercmo_skills  # noqa: WPS433 — lazy: optional heavy-ish import, env must be prepared first

    return supercmo_skills


def sync_keys() -> dict[str, bool]:
    """Copy the HOUSE media keys (settings store, then env) into the client's process env.
    Returns {key_name: is_set}. A key removed from the store is removed from the env too.
    Never returns a value."""
    from ..secrets import get_secret, reset_key_overrides, set_key_overrides

    present: dict[str, bool] = {}
    with _env_lock:
        # House keys only: drop any per-request (tenant BYOK) overrides while reading, so a
        # customer's own GEMINI/… key can never land in the shared process environment.
        tok = set_key_overrides(None)
        try:
            for name in KEY_NAMES:
                v = get_secret(name)
                if v:
                    os.environ[name] = v
                else:
                    os.environ.pop(name, None)
                present[name] = bool(v)
        finally:
            reset_key_overrides(tok)
    return present


# --------------------------------------------------------------------------- #
# Sandboxed references
# --------------------------------------------------------------------------- #
def _is_remote(ref: str) -> bool:
    return ref.startswith(("http://", "https://", "data:"))


def _check_ref(ref: Any, roots: list[Path]) -> Optional[str]:
    """None when ``ref`` is a URL/data URI or a local path inside one of ``roots``; else an
    error string. Rejects file:// and ~ expansions outright (both reach outside the sandbox)."""
    if not isinstance(ref, str) or not ref.strip():
        return "an empty reference"
    r = ref.strip()
    if _is_remote(r):
        return None
    if r.startswith("file://") or r.startswith("~"):
        return f"reference must be a workspace path or a URL: {os.path.basename(r)}"
    try:
        p = Path(r)
        p = (roots[0] / p) if not p.is_absolute() and roots else p
        rp = p.resolve()
    except Exception:
        return "reference path is not valid"
    for root in roots:
        try:
            rp.relative_to(root.resolve())
            return None
        except ValueError:
            continue
    return f"reference is outside the job workspace: {os.path.basename(r)}"


def _absolutize(ref: Any, root: Optional[Path]) -> Any:
    if isinstance(ref, str) and ref.strip() and not _is_remote(ref.strip()) and root is not None:
        p = Path(ref.strip())
        if not p.is_absolute():
            return str((root / p).resolve())
    return ref


def guard_args(args: dict, roots: list[Path]) -> tuple[dict, Optional[str]]:
    """Sandbox-check every file-like field of a tool call (top level and inside ``requests``
    / ``clips`` / ``jobs``) and make relative paths absolute against the first root. Returns
    (args, None) or (args, error)."""
    out = copy.deepcopy(args or {})
    root = roots[0] if roots else None

    def _one(d: dict) -> Optional[str]:
        for f in _REF_FIELDS:
            if f not in d or d[f] in (None, "", []):
                continue
            v = d[f]
            if isinstance(v, list):
                for i, item in enumerate(v):
                    if f == "clips" and isinstance(item, dict):
                        for k in ("path", "url", "clip"):
                            if item.get(k):
                                err = _check_ref(item[k], roots)
                                if err:
                                    return err
                                item[k] = _absolutize(item[k], root)
                        continue
                    err = _check_ref(item, roots)
                    if err:
                        return err
                    v[i] = _absolutize(item, root)
            else:
                err = _check_ref(v, roots)
                if err:
                    return err
                d[f] = _absolutize(v, root)
        return None

    if not roots:
        return out, None
    err = _one(out)
    if err:
        return out, err
    for key in ("requests", "jobs"):
        items = out.get(key)
        if isinstance(items, list):
            for it in items:
                if isinstance(it, dict):
                    err = _one(it)
                    if err:
                        return out, err
                    if key == "jobs" and root is not None:
                        it["output_dir"] = str(root / "media")   # a handle may only write into the sandbox
    return out, None


# --------------------------------------------------------------------------- #
# Result shaping
# --------------------------------------------------------------------------- #
def _fix_hint(res: Any) -> Any:
    """Replace the client's setup hints (npx login / ~/.supercmo/.env) with AdPilot's."""
    if isinstance(res, dict):
        if res.get("error") == "no_provider_configured":
            res["hint"] = SETUP_HINT
        for k, v in list(res.items()):
            if isinstance(v, (dict, list)):
                res[k] = _fix_hint(v)
    elif isinstance(res, list):
        return [_fix_hint(x) for x in res]
    return res


def _results(res: dict) -> list[dict]:
    if isinstance(res.get("results"), list):
        return [r for r in res["results"] if isinstance(r, dict)]
    return [res]


def charge_for(tool: str, args: dict, result: dict) -> int:
    """Credits a finished call consumed — 0 for dry runs, failures and free tools. Counted
    on what actually came back (images produced, clips rendered), not on what was asked."""
    if not isinstance(result, dict) or result.get("_dry_run") or args.get("dry_run"):
        return 0
    if tool not in PAID_TOOLS:
        return 0
    total = 0
    if tool == "image_generate":
        for r in _results(result):
            if r.get("ok") and isinstance(r.get("images"), list):
                total += billing.media_credits(tool, len(r["images"]))
    elif tool == "video_generate":
        reqs = {i: r for i, r in enumerate(args.get("requests") or []) if isinstance(r, dict)}
        for i, r in enumerate(_results(result)):
            if r.get("ok") and (r.get("video") or r.get("status") == "pending"):
                secs = r.get("duration") or (r.get("video") or {}).get("duration") \
                    or reqs.get(i, {}).get("duration")
                total += billing.media_credits(tool, 1, seconds=secs)
    elif tool == "audio_generate":
        total += sum(billing.media_credits(tool, 1) for r in _results(result) if r.get("ok"))
    else:
        total += sum(billing.media_credits(tool, 1) for r in _results(result) if r.get("ok"))
    return total


def estimate(tool: str, args: dict) -> int:
    """Upper-bound credits a call could cost — checked against the job budget BEFORE calling."""
    if tool not in PAID_TOOLS or args.get("dry_run"):
        return 0
    reqs = args.get("requests")
    n = len(reqs) if isinstance(reqs, list) and reqs else 1
    if tool == "video_generate":
        return sum(billing.media_credits(tool, 1, seconds=(r or {}).get("duration") if isinstance(r, dict) else None)
                   for r in (reqs if isinstance(reqs, list) and reqs else [{}]))
    return billing.media_credits(tool, n)


# --------------------------------------------------------------------------- #
# The tools
# --------------------------------------------------------------------------- #
def _batch(reqs: Any, one: Callable[[dict], dict], noun: str, dry_run: bool, width: int = 4) -> dict:
    s = _client()
    if not isinstance(reqs, list) or not reqs:
        return {"ok": False, "error": f"requests must be a non-empty list of {noun} request objects (1-10)."}
    if len(reqs) > 10:
        return {"ok": False, "error": f"at most 10 requests per call; got {len(reqs)}.", "hint": "split into more calls"}

    def _safe(r):
        if not isinstance(r, dict):
            return {"ok": False, "error": "each request must be an object."}
        try:
            return one(r)
        except Exception as e:  # never let one failure take the batch (and its paid siblings) down
            return {"ok": False, "error": f"{type(e).__name__}: {str(e)[:200]}"}

    if dry_run or len(reqs) == 1:
        results = [_safe(r) for r in reqs]
    else:
        with ThreadPoolExecutor(max_workers=max(1, min(width, len(reqs)))) as ex:
            results = list(ex.map(_safe, reqs))
    return s.batch_envelope(results, noun)


def _num(v, cast=float):
    try:
        return cast(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def call(name: str, args: Optional[dict] = None, *, workspace: Optional[Path] = None,
         extra_roots: Optional[list[Path]] = None, dry_run: bool = False) -> dict:
    """Run one media tool. ``workspace`` is the job directory: generated files go to
    ``<workspace>/media`` and local references must sit inside it (or ``extra_roots``).
    ``dry_run=True`` forces a free preview on every generation. Returns the tool's JSON
    result; never raises for a tool-level problem."""
    args = dict(args or {})
    if name not in TOOL_NAMES:
        return {"ok": False, "error": f"unknown media tool: {name}", "tools": list(TOOL_NAMES)}
    roots = [Path(workspace)] if workspace else []
    roots += [Path(r) for r in (extra_roots or [])]
    if roots:
        args, err = guard_args(args, roots)
        if err:
            return {"ok": False, "error": "unsafe_reference", "hint": err}
    dry = bool(dry_run or args.get("dry_run"))
    out_dir = str(Path(workspace) / "media") if workspace else None
    if out_dir:
        Path(out_dir).mkdir(parents=True, exist_ok=True)
    sync_keys()
    s = _client()
    try:
        res = _dispatch(s, name, args, dry, out_dir)
    except Exception as e:
        res = {"ok": False, "error": f"{type(e).__name__}: {str(e)[:300]}"}
    res = _fix_hint(res)
    if isinstance(res, dict) and dry and name in PAID_TOOLS:
        res.setdefault("_dry_run", True)
    return res


def _dispatch(s, name: str, args: dict, dry: bool, out_dir: Optional[str]) -> dict:
    if name == "setup_status":
        return setup_status(check=bool(args.get("check", False)))
    if name == "list_image_models":
        return s.catalog.image_models_listing(args.get("query"))
    if name == "list_video_models":
        return s.catalog.video_models_listing(args.get("query"))
    if name == "list_audio_models":
        return s.catalog.audio_models_listing(args.get("query"))
    if name == "list_research_sources":
        return s.catalog.research_sources_listing(args.get("query"))
    if name == "list_voices":
        return s.list_voices(search=args.get("search"), gender=args.get("gender"), accent=args.get("accent"),
                             age=args.get("age"), use_case=args.get("use_case"), language=args.get("language"),
                             limit=_num(args.get("limit"), int) or 8)
    if name == "image_generate":
        return _batch(args.get("requests"), lambda r: s.image_generate(
            prompt=r.get("prompt"), model=r.get("model"), aspect_ratio=r.get("aspect_ratio"),
            resolution=r.get("resolution"), reference_images=r.get("reference_images"),
            dry_run=dry, output_dir=out_dir), "image", dry, width=3)
    if name == "video_generate":
        return _batch(args.get("requests"), lambda r: s.video_generate(
            prompt=r.get("prompt"), model=r.get("model"), aspect_ratio=r.get("aspect_ratio"),
            duration=_num(r.get("duration"), int), resolution=r.get("resolution"),
            start_frame_image=r.get("start_frame_image"), end_frame_image=r.get("end_frame_image"),
            reference_images=r.get("reference_images"), reference_videos=r.get("reference_videos"),
            reference_audios=r.get("reference_audios"), generate_audio=r.get("generate_audio"),
            dry_run=dry, output_dir=out_dir), "clip", dry, width=3)
    if name == "audio_generate":
        def _audio(r):
            knobs = {k: _num(r.get(k)) for k in ("speed", "stability", "style", "similarity_boost") if r.get(k) is not None}
            return s.audio_generate(text=r.get("text"), type=r.get("type") or "speech", model=r.get("model"),
                                    voice=r.get("voice"), format=r.get("format"), dry_run=dry,
                                    output_dir=out_dir, **knobs)
        return _batch(args.get("requests"), _audio, "clip", dry, width=4)
    if name == "url_extraction":
        if not args.get("url"):
            return {"ok": False, "error": "url is required"}
        return s.url_extraction(url=args.get("url"), prompt=args.get("prompt"), schema=args.get("schema"), dry_run=dry)
    if name in ("image_analysis", "video_analysis"):
        key = "image" if name == "image_analysis" else "video"
        fn = s.image_analysis if key == "image" else s.video_analysis
        reqs = args.get("requests")
        if reqs is None:
            if not args.get(key):
                return {"ok": False, "error": f"{key} is required — pass one {key}, or a `requests` list."}
            return fn(**{key: args.get(key)}, prompt=args.get("prompt"), dry_run=dry)
        if args.get(key):
            return {"ok": False, "error": f"pass either {key} or requests, not both."}
        return _batch(reqs, lambda r: fn(**{key: r.get(key)}, prompt=r.get("prompt"), dry_run=dry), key, dry, width=4)
    if name == "social_research":
        with _env_lock:   # research persists its pulls under $SUPERCMO_OUTPUT_DIR — pin it to this job
            prev = os.environ.get("SUPERCMO_OUTPUT_DIR")
            if out_dir:
                os.environ["SUPERCMO_OUTPUT_DIR"] = out_dir
            try:
                return s.social_research(platform=args.get("platform"), endpoint=args.get("endpoint"),
                                         params=args.get("params"), dry_run=dry, fields=args.get("fields"))
            finally:
                if prev is None:
                    os.environ.pop("SUPERCMO_OUTPUT_DIR", None)
                else:
                    os.environ["SUPERCMO_OUTPUT_DIR"] = prev
    if name == "transcribe":
        return s.transcribe(audio=args.get("audio"), language=args.get("language"), model=args.get("model"), dry_run=dry)
    if name == "video_stitch":
        return s.video_stitch(clips=args.get("clips"), music=args.get("music"), subtitles=args.get("subtitles"),
                              narration=args.get("narration"), output=args.get("output"), output_dir=out_dir, dry_run=dry)
    if name == "caption_video":
        return s.caption_video(video=args.get("video"), transcript=args.get("transcript"), style=args.get("style"),
                               output=args.get("output"), output_dir=out_dir, dry_run=dry)
    if name == "video_overlay":
        return s.video_overlay(video=args.get("video"), logo=args.get("logo"),
                               logo_position=args.get("logo_position") or "bottom-right",
                               logo_scale=_num(args.get("logo_scale")) or 0.15, texts=args.get("texts"),
                               end_card=args.get("end_card"), end_card_duration=_num(args.get("end_card_duration")) or 3.0,
                               output=args.get("output"), output_dir=out_dir, dry_run=dry)
    if name == "job_status":
        jobs = args.get("jobs")
        if isinstance(jobs, dict):
            jobs = [jobs]
        if not isinstance(jobs, list) or not jobs:
            return {"ok": False, "error": "jobs must be a non-empty list of pending job handles."}
        if len(jobs) > 10:
            return {"ok": False, "error": f"at most 10 jobs per call; got {len(jobs)}."}
        return s.batch_envelope([s.job_status(j) for j in jobs], "job")
    return {"ok": False, "error": f"unknown media tool: {name}"}


def setup_status(check: bool = False) -> dict:
    """Which media keys are set and which capabilities are ready — names and booleans only,
    never values. ``check=True`` runs the client's free key-validity probes."""
    sync_keys()
    s = _client()
    from supercmo_skills import readiness

    try:
        st = readiness.status(check=bool(check))
    except Exception as e:
        st = {"ok": False, "error": f"{type(e).__name__}: {str(e)[:200]}", "providers": [], "capabilities": {}}
    st["source"] = "AdPilot settings store (Settings → API keys), then the server environment"
    for p in st.get("providers") or []:
        if isinstance(p, dict) and p.get("env_var") in KEY_ENABLES:
            p["enables"] = KEY_ENABLES[p["env_var"]]
    if isinstance(st.get("managed"), dict):
        st["managed"]["setup"] = ("optional: paste a SUPERCMO_API_KEY in Settings → API keys to use the "
                                  "upstream managed pay-per-use lane instead of vendor keys")
    if st.get("hint"):
        st["hint"] = SETUP_HINT
    st["ffmpeg"] = bool(shutil.which("ffmpeg"))
    return st


def models() -> dict:
    """The model catalogue the skills route across (image, video, audio) — free, no key."""
    s = _client()
    return {"image": s.catalog.image_models_listing(), "video": s.catalog.video_models_listing(),
            "audio": s.catalog.audio_models_listing(), "research": s.catalog.research_sources_listing()}


def tool_specs() -> list[dict]:
    """JSON schemas for every tool, for the skill runtime's prompt and the API docs."""
    s = _client()
    from supercmo_skills import tool_specs as ts

    out = []
    pairs = {
        "image_generate": ("IMAGE_GENERATE", ts.IMAGE_GENERATE_REQUIRED),
        "list_image_models": ("LIST_IMAGE_MODELS", ts.LIST_IMAGE_MODELS_REQUIRED),
        "video_generate": ("VIDEO_GENERATE", ts.VIDEO_GENERATE_REQUIRED),
        "list_video_models": ("LIST_VIDEO_MODELS", ts.LIST_VIDEO_MODELS_REQUIRED),
        "audio_generate": ("AUDIO_GENERATE", ts.AUDIO_GENERATE_REQUIRED),
        "list_audio_models": ("LIST_AUDIO_MODELS", ts.LIST_AUDIO_MODELS_REQUIRED),
        "list_voices": ("LIST_VOICES", ts.LIST_VOICES_REQUIRED),
        "job_status": ("JOB_STATUS", ts.JOB_STATUS_REQUIRED),
        "video_stitch": ("VIDEO_STITCH", ts.VIDEO_STITCH_REQUIRED),
        "caption_video": ("CAPTION_VIDEO", ts.CAPTION_VIDEO_REQUIRED),
        "video_overlay": ("VIDEO_OVERLAY", ts.VIDEO_OVERLAY_REQUIRED),
        "transcribe": ("TRANSCRIBE", ts.TRANSCRIBE_REQUIRED),
        "social_research": ("SOCIAL_RESEARCH", ts.SOCIAL_RESEARCH_REQUIRED),
        "list_research_sources": ("LIST_RESEARCH_SOURCES", ts.LIST_RESEARCH_SOURCES_REQUIRED),
        "image_analysis": ("IMAGE_ANALYSIS", ts.IMAGE_ANALYSIS_REQUIRED),
        "video_analysis": ("VIDEO_ANALYSIS", ts.VIDEO_ANALYSIS_REQUIRED),
    }
    for name, (prefix, required) in pairs.items():
        out.append({"name": name, "description": getattr(ts, f"{prefix}_DESCRIPTION"),
                    "input_schema": ts.object_schema(getattr(ts, f"{prefix}_PROPERTIES"), required)})
    out.append({"name": "url_extraction", "description": (
        "Extract structured data from a web page — a product listing or any URL — guided by a prompt "
        "and/or a JSON schema. Returns the requested fields and gallery image URLs as compact JSON plus "
        "page metadata. Omit prompt and schema to get the page's own text (markdown), its branding "
        "(colours, fonts, logo) and a screenshot URL instead. dry_run previews the request."),
        "input_schema": {"type": "object", "properties": {
            "url": {"type": "string"}, "prompt": {"type": "string"}, "schema": {"type": "object"},
            "dry_run": {"type": "boolean", "default": False}}, "required": ["url"], "additionalProperties": False}})
    out.append({"name": "setup_status", "description": (
        "Which media keys are configured and which capabilities (image / video / audio / vision / "
        "extraction / research) are ready. check=true runs a free key-validity probe. Names and "
        "booleans only — never key values."),
        "input_schema": {"type": "object", "properties": {"check": {"type": "boolean", "default": False}},
                         "additionalProperties": False}})
    _ = s
    return out
