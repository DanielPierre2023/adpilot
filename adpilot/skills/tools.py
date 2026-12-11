"""The tools a running skill may call, bound to one job's workspace.

Layout of a job workspace (``<data_dir>/skills/jobs/<job id>/``)::

    inputs/    files the user attached to the job (read-only for the agent)
    files/     the job's working folder (briefs, scripts, ledgers, notes)
    media/     everything the media tools render (images, clips, audio)
    company/   -> the brand's persistent folder (brand.md, competitors.md, ...)

``company/`` is a symlink into ``<data_dir>/skills/brands/<account>/<brand>/company`` so what
one job learns about a brand (the profile, competitors, product sheets) is there for the next.

Every path the agent passes is relative to the workspace and is resolved and checked to stay
inside it (or inside the brand folder it links to): no absolute paths, no ``..``, no ``~``, no
symlinks the agent could plant. Media tools get the same roots (see ``adpilot.media.call``).
Scripts run with ``python -I`` in a scrubbed environment (no keys), with a timeout and
arguments that are either flags or workspace paths. Downloads go through the SSRF guard.
"""
from __future__ import annotations

import json
import mimetypes
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional

from .. import media
from ..netguard import UnsafeURLError, safe_get
from .loader import Skill, SkillError, get_skill

TOP_DIRS = ("inputs", "files", "media", "company")
WRITABLE_DIRS = ("files", "media", "company")
MAX_WRITE_BYTES = 2 * 1024 * 1024          # a text file the agent writes
MAX_READ_CHARS = 60_000                     # returned to the agent per read
MAX_FETCH_BYTES = 40 * 1024 * 1024          # one downloaded asset
FETCH_TIMEOUT_S = 30
SCRIPT_TIMEOUT_S = 120
SCRIPT_OUTPUT_CHARS = 20_000
_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
       "Chrome/124.0 Safari/537.36 AdPilot/1.0")
_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")

FILE_TOOLS = ("workspace_write", "workspace_read", "workspace_list", "fetch_file", "run_script",
              "brand_profile")
TOOL_NAMES = tuple(media.TOOL_NAMES) + FILE_TOOLS


class WorkspaceError(ValueError):
    pass


def safe_filename(name: str, default: str = "file") -> str:
    base = os.path.basename((name or "").replace("\\", "/")).strip()
    base = _SAFE_NAME.sub("_", base).strip("._") or default
    return base[:120]


class Workspace:
    """One job's sandbox on disk."""

    def __init__(self, root: Path, company: Optional[Path] = None):
        self.root = Path(root)
        self.company = Path(company) if company else None

    # --- setup ---------------------------------------------------------------- #
    def ensure(self) -> "Workspace":
        self.root.mkdir(parents=True, exist_ok=True)
        for d in ("inputs", "files", "media"):
            (self.root / d).mkdir(exist_ok=True)
        link = self.root / "company"
        if self.company is not None:
            self.company.mkdir(parents=True, exist_ok=True)
            if not link.exists() and not link.is_symlink():
                try:
                    link.symlink_to(self.company, target_is_directory=True)
                except OSError:
                    link.mkdir(exist_ok=True)      # no symlinks here: a per-job folder instead
                    self.company = link
        else:
            link.mkdir(exist_ok=True)
            self.company = link
        return self

    @property
    def roots(self) -> list[Path]:
        out = [self.root]
        if self.company is not None:
            out.append(self.company)
        return out

    # --- path resolution ------------------------------------------------------ #
    def resolve(self, rel: str, *, for_write: bool = False) -> Path:
        """``rel`` (workspace-relative) -> absolute path inside the sandbox, or raise."""
        if not isinstance(rel, str) or not rel.strip():
            raise WorkspaceError("path is required")
        r = rel.strip().replace("\\", "/")
        if r.startswith(("/", "~")) or r.startswith("file:") or "\x00" in r:
            raise WorkspaceError("path must be relative to the workspace (e.g. files/brief.md)")
        parts = [p for p in r.split("/") if p not in ("", ".")]
        if not parts or ".." in parts:
            raise WorkspaceError("path may not contain '..'")
        if parts[0] not in TOP_DIRS:
            raise WorkspaceError(f"path must start with one of {', '.join(TOP_DIRS)}/")
        if for_write and parts[0] not in WRITABLE_DIRS:
            raise WorkspaceError(f"{parts[0]}/ is read-only; write under {', '.join(WRITABLE_DIRS)}/")
        p = self.root.joinpath(*parts)
        # resolve what exists so far (symlinks included) and check it stays inside a root
        probe = p
        while not probe.exists() and probe != probe.parent:
            probe = probe.parent
        rp = probe.resolve()
        if not any(self._inside(rp, root.resolve()) for root in self.roots):
            raise WorkspaceError("path escapes the workspace")
        return p

    @staticmethod
    def _inside(p: Path, root: Path) -> bool:
        try:
            p.relative_to(root)
            return True
        except ValueError:
            return False

    def relpath(self, p: Path) -> str:
        """Absolute path -> the workspace-relative form the agent uses (company paths too)."""
        rp = Path(p).resolve()
        for name, root in (("", self.root), ("company", self.company)):
            if root is None:
                continue
            try:
                rel = rp.relative_to(root.resolve())
            except ValueError:
                continue
            return str(Path(name) / rel).replace("\\", "/") if name else str(rel).replace("\\", "/")
        return str(p)

    def exists(self, rel: str) -> bool:
        try:
            return self.resolve(rel).is_file()
        except WorkspaceError:
            return False

    # --- file tools ----------------------------------------------------------- #
    def write_text(self, rel: str, content: str, *, append: bool = False) -> dict:
        if not isinstance(content, str):
            content = json.dumps(content, ensure_ascii=False, indent=2)
        if len(content.encode("utf-8")) > MAX_WRITE_BYTES:
            raise WorkspaceError(f"content is over {MAX_WRITE_BYTES // 1024} KB")
        p = self.resolve(rel, for_write=True)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a" if append else "w", encoding="utf-8") as f:
            f.write(content)
        return {"ok": True, "path": self.relpath(p), "size_bytes": p.stat().st_size}

    def read_text(self, rel: str, *, max_chars: int = MAX_READ_CHARS, offset: int = 0) -> dict:
        p = self.resolve(rel)
        if not p.is_file():
            raise WorkspaceError(f"no such file: {rel}")
        mt = mimetypes.guess_type(p.name)[0] or ""
        if mt.startswith(("image/", "video/", "audio/")) or p.suffix.lower() in (".png", ".jpg", ".jpeg",
                                                                                  ".webp", ".mp4", ".mp3", ".wav"):
            return {"ok": True, "path": rel, "binary": True, "content_type": mt, "size_bytes": p.stat().st_size,
                    "hint": "a media file: pass its path to image_analysis / video_analysis instead of reading it"}
        text = p.read_text(encoding="utf-8", errors="replace")
        max_chars = max(200, min(int(max_chars or MAX_READ_CHARS), MAX_READ_CHARS))
        chunk = text[offset: offset + max_chars]
        return {"ok": True, "path": rel, "content": chunk, "size_chars": len(text),
                "truncated": offset + max_chars < len(text)}

    def list_files(self, rel: str = "", *, limit: int = 400) -> dict:
        base = self.root if not rel or rel.strip() in (".", "/") else self.resolve(rel)
        if not base.exists():
            return {"ok": True, "path": rel or ".", "files": []}
        out = []
        for p in sorted(base.rglob("*")):
            if p.is_file():
                try:
                    out.append({"path": self.relpath(p), "size_bytes": p.stat().st_size})
                except OSError:
                    continue
            if len(out) >= limit:
                break
        return {"ok": True, "path": rel or ".", "files": out, "truncated": len(out) >= limit}

    def fetch(self, url: str, rel: str) -> dict:
        """Download a public URL into the workspace (SSRF-guarded, size-capped)."""
        if not isinstance(url, str) or not url.strip():
            raise WorkspaceError("url is required")
        dest = self.resolve(rel, for_write=True)
        try:
            resp = safe_get(url.strip(), headers={"User-Agent": _UA, "Accept": "*/*"},
                            timeout=FETCH_TIMEOUT_S, stream=True)
        except UnsafeURLError as e:
            return {"ok": False, "error": "unsafe_url", "hint": str(e)}
        except Exception as e:
            return {"ok": False, "error": "fetch_failed", "hint": f"{type(e).__name__}: {str(e)[:160]}"}
        if resp.status_code >= 400:
            return {"ok": False, "error": "fetch_failed", "hint": f"HTTP {resp.status_code}"}
        clen = resp.headers.get("content-length")
        if clen and clen.isdigit() and int(clen) > MAX_FETCH_BYTES:
            return {"ok": False, "error": "too_large", "hint": f"over {MAX_FETCH_BYTES // (1024 * 1024)} MB"}
        dest.parent.mkdir(parents=True, exist_ok=True)
        size = 0
        tmp = dest.with_name(dest.name + ".part")
        try:
            with open(tmp, "wb") as f:
                for chunk in resp.iter_content(chunk_size=65536):
                    if not chunk:
                        continue
                    size += len(chunk)
                    if size > MAX_FETCH_BYTES:
                        raise WorkspaceError("too_large")
                    f.write(chunk)
            os.replace(tmp, dest)
        except WorkspaceError:
            tmp.unlink(missing_ok=True)
            return {"ok": False, "error": "too_large", "hint": f"over {MAX_FETCH_BYTES // (1024 * 1024)} MB"}
        except Exception as e:
            tmp.unlink(missing_ok=True)
            return {"ok": False, "error": "fetch_failed", "hint": f"{type(e).__name__}: {str(e)[:160]}"}
        finally:
            try:
                resp.close()
            except Exception:
                pass
        ctype = (resp.headers.get("content-type") or "").split(";")[0].strip()
        return {"ok": True, "path": self.relpath(dest), "size_bytes": size, "content_type": ctype}

    def run_script(self, skill: Skill, script: str, args: Optional[list] = None) -> dict:
        """Run one of the skill's own ``scripts/*.py`` with cwd = the workspace."""
        name = safe_filename(script or "")
        if name not in skill.scripts:
            raise WorkspaceError(f"{skill.name} has no script {script!r}. Available: {', '.join(skill.scripts) or '(none)'}")
        clean: list[str] = []
        for a in (args or []):
            if not isinstance(a, (str, int, float)):
                raise WorkspaceError("script args must be strings")
            a = str(a)
            if a.startswith("-") or re.fullmatch(r"[A-Za-z0-9_.:-]+", a):
                clean.append(a)
                continue
            # anything path-like must be a workspace path; hand the script its absolute form
            clean.append(str(self.resolve(a)))
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(self.root),
               "LANG": "C.UTF-8", "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
        try:
            proc = subprocess.run([sys.executable, "-I", str(skill.path / "scripts" / name), *clean],
                                  cwd=str(self.root), env=env, capture_output=True, text=True,
                                  timeout=SCRIPT_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "timeout", "hint": f"script ran over {SCRIPT_TIMEOUT_S}s"}
        out = {"ok": proc.returncode == 0, "returncode": proc.returncode,
               "stdout": proc.stdout[-SCRIPT_OUTPUT_CHARS:], "stderr": proc.stderr[-SCRIPT_OUTPUT_CHARS:]}
        if proc.returncode != 0:
            out["error"] = "script_failed"
        return out


# --------------------------------------------------------------------------- #
# Dispatch
# --------------------------------------------------------------------------- #
def brand_markdown(brand: Any) -> str:
    """A BrandProfile -> the ``company/brand.md`` the skills read."""
    if brand is None:
        return "# Brand\n\n(no brand selected for this job)\n"
    g = (lambda k, d=None: getattr(brand, k, d)) if not isinstance(brand, dict) else (lambda k, d=None: brand.get(k, d))
    lines = [f"# {g('name') or g('slug')}", "", f"- Website: {g('url') or ''}"]
    if g("tagline"):
        lines.append(f"- Tagline: {g('tagline')}")
    if g("description"):
        lines += ["", "## What they do", str(g("description"))]
    if g("audience"):
        lines += ["", "## Audience", str(g("audience"))]
    for key, title in (("value_props", "Value propositions"), ("products", "Products / services"),
                       ("tone", "Tone of voice"), ("keywords", "Keywords")):
        vals = g(key) or []
        if vals:
            lines += ["", f"## {title}"] + [f"- {v}" for v in vals]
    colors = g("colors") or []
    if colors:
        lines += ["", "## Visual identity"]
        for c in colors:
            hx = getattr(c, "hex", None) or (c.get("hex") if isinstance(c, dict) else None)
            role = getattr(c, "role", None) or (c.get("role") if isinstance(c, dict) else None) or ""
            lines.append(f"- Colour {hx} {role}".rstrip())
        for f in (g("fonts") or []):
            lines.append(f"- Font: {f}")
    if g("logo_url"):
        lines.append(f"- Logo: {g('logo_url')}")
    langs = g("languages") or []
    lines += ["", f"- Languages: {', '.join(langs) if langs else 'en'}", f"- Default CTA: {g('default_cta') or ''}",
              f"- Landing page: {g('default_landing_url') or g('url') or ''}", f"- Currency: {g('currency') or ''}"]
    if g("notes"):
        lines += ["", "## Notes", str(g("notes"))]
    targets = g("targets") or []
    if targets:
        lines += ["", "## Mapped targets (sections / products with their own landing URL)"]
        for t in targets[:30]:
            if isinstance(t, dict):
                lines.append(f"- {t.get('title') or t.get('name') or t.get('url')}: {t.get('url') or ''}"
                             f"{(' — ' + str(t.get('purpose'))) if t.get('purpose') else ''}")
    return "\n".join(lines) + "\n"


def tool_index(brief: bool = True) -> str:
    """Markdown list of every tool (name — what it does — required args) for the prompt."""
    rows = []
    try:
        specs = media.tool_specs()
    except Exception:
        specs = [{"name": n, "description": "", "input_schema": {}} for n in media.TOOL_NAMES]
    for sp in specs:
        req = (sp.get("input_schema") or {}).get("required") or []
        props = list(((sp.get("input_schema") or {}).get("properties") or {}).keys())
        desc = (sp.get("description") or "").strip().replace("\n", " ")
        if brief:
            desc = desc[:400]
        rows.append(f"- `{sp['name']}` — {desc} Args: {', '.join(props) or '(none)'}"
                    f"{'; required: ' + ', '.join(req) if req else ''}")
    rows += [
        "- `workspace_write` — write a text file into the workspace. Args: path (files/… media/… company/…), content, append (bool)",
        "- `workspace_read` — read a text file from the workspace. Args: path, max_chars, offset",
        "- `workspace_list` — list files under a workspace folder. Args: path (optional)",
        "- `fetch_file` — download a public URL (image, video, PDF, page) into the workspace. Args: url, path (destination, e.g. files/product-images/p1.jpg); required: url, path",
        "- `run_script` — run one of a skill's own scripts/*.py with the workspace as cwd. Args: skill, script, args (list of flags / workspace paths); required: skill, script",
        "- `brand_profile` — the brand's AdPilot profile as JSON (name, url, tagline, audience, products, colours, targets). Args: (none)",
    ]
    return "\n".join(rows)


def _relativize(obj: Any, ws: Workspace) -> Any:
    """Absolute paths inside the sandbox -> workspace-relative (what the agent and the browser
    use; server paths never leave the process)."""
    if isinstance(obj, str):
        if obj.startswith("/") or (len(obj) > 2 and obj[1] == ":"):
            for root in ws.roots:
                try:
                    Path(obj).resolve().relative_to(root.resolve())
                    return ws.relpath(Path(obj))
                except (ValueError, OSError):
                    continue
        return obj
    if isinstance(obj, list):
        return [_relativize(x, ws) for x in obj]
    if isinstance(obj, dict):
        return {k: _relativize(v, ws) for k, v in obj.items()}
    return obj


def run_tool(name: str, args: Optional[dict], ws: Workspace, *, brand: Any = None,
             dry_run: bool = False) -> dict:
    """Execute one tool against ``ws``. Never raises: tool-level problems come back as
    ``{"ok": false, "error": ..., "hint": ...}`` for the agent to act on."""
    args = dict(args or {})
    try:
        if name in media.TOOL_NAMES:
            extra = [r for r in ws.roots[1:]]
            res = media.call(name, args, workspace=ws.root, extra_roots=extra, dry_run=dry_run)
            return _relativize(res, ws)
        if name == "workspace_write":
            return ws.write_text(args.get("path"), args.get("content", ""), append=bool(args.get("append")))
        if name == "workspace_read":
            return ws.read_text(args.get("path"), max_chars=int(args.get("max_chars") or MAX_READ_CHARS),
                                offset=max(0, int(args.get("offset") or 0)))
        if name == "workspace_list":
            return ws.list_files(args.get("path") or "")
        if name == "fetch_file":
            return ws.fetch(args.get("url"), args.get("path"))
        if name == "run_script":
            sk = get_skill(str(args.get("skill") or ""))
            return ws.run_script(sk, str(args.get("script") or ""), args.get("args") or [])
        if name == "brand_profile":
            if brand is None:
                return {"ok": True, "brand": None, "hint": "no brand selected for this job"}
            data = brand.model_dump() if hasattr(brand, "model_dump") else dict(brand)
            return {"ok": True, "brand": data}
        return {"ok": False, "error": "unknown_tool", "hint": f"unknown tool {name!r}", "tools": list(TOOL_NAMES)}
    except (WorkspaceError, SkillError) as e:
        return {"ok": False, "error": "invalid_args", "hint": str(e)}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}", "hint": str(e)[:300]}
