"""Load the playbooks in ``skills/`` into a registry.

A skill is a folder ``skills/<name>/`` with ``SKILL.md`` (YAML frontmatter: name,
description, metadata) plus optional ``references/*.md`` the playbook tells the agent to read
at a given step, and ``scripts/*.py`` it may run (``run_script``). The folder name must match
the frontmatter ``name`` — that is the id every other skill triggers it by.
"""
from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import yaml

from ..config import ROOT

SKILLS_DIR = ROOT / "skills"
_FM = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)
_lock = threading.Lock()
_cache: dict = {"dir": None, "skills": None}


class SkillError(ValueError):
    pass


@dataclass
class Skill:
    name: str
    description: str
    path: Path
    body: str                                   # SKILL.md without the frontmatter
    metadata: dict = field(default_factory=dict)
    references: list[str] = field(default_factory=list)   # relative paths, e.g. references/x.md
    scripts: list[str] = field(default_factory=list)      # file names under scripts/

    @property
    def summary(self) -> str:
        return str((self.metadata or {}).get("summary") or self.description.split(". ")[0])[:300]

    @property
    def category(self) -> str:
        return str((self.metadata or {}).get("category") or "creative")

    def public(self) -> dict:
        return {"name": self.name, "description": self.description, "summary": self.summary,
                "category": self.category, "version": str((self.metadata or {}).get("version") or ""),
                "references": list(self.references), "scripts": list(self.scripts)}


def _parse(path: Path) -> Skill:
    text = path.read_text(encoding="utf-8")
    m = _FM.match(text)
    if not m:
        raise SkillError(f"{path}: missing frontmatter")
    fm = yaml.safe_load(m.group(1)) or {}
    name = str(fm.get("name") or "").strip()
    if not name or name != path.parent.name:
        raise SkillError(f"{path}: frontmatter name {name!r} must equal the folder name {path.parent.name!r}")
    desc = str(fm.get("description") or "").strip()
    if not desc:
        raise SkillError(f"{path}: missing description")
    folder = path.parent
    refs = sorted(str(p.relative_to(folder)).replace("\\", "/")
                  for p in (folder / "references").glob("*.md")) if (folder / "references").is_dir() else []
    scripts = sorted(p.name for p in (folder / "scripts").glob("*.py")) if (folder / "scripts").is_dir() else []
    return Skill(name=name, description=desc, path=folder, body=text[m.end():].strip() + "\n",
                 metadata=dict(fm.get("metadata") or {}), references=refs, scripts=scripts)


def load_skills(directory: Optional[Path] = None, *, refresh: bool = False) -> dict[str, Skill]:
    """All skills in ``directory`` (default ``skills/``), keyed by name. Cached per directory."""
    directory = Path(directory or SKILLS_DIR)
    with _lock:
        if not refresh and _cache["skills"] is not None and _cache["dir"] == directory:
            return dict(_cache["skills"])
        out: dict[str, Skill] = {}
        if directory.is_dir():
            for sk in sorted(directory.glob("*/SKILL.md")):
                s = _parse(sk)
                out[s.name] = s
        _cache["dir"], _cache["skills"] = directory, out
        return dict(out)


def get_skill(name: str, directory: Optional[Path] = None) -> Skill:
    skills = load_skills(directory)
    key = (name or "").strip().lower()
    if key not in skills:
        raise SkillError(f"unknown skill {name!r}. Known: {', '.join(sorted(skills))}")
    return skills[key]


def read_reference(skill: Skill, rel: str) -> str:
    """A skill's reference file by relative path (``references/x.md``). Only Markdown files
    inside the skill folder are served — no traversal, no other file types."""
    rel = (rel or "").strip().replace("\\", "/")
    while rel.startswith("./"):
        rel = rel[2:]
    if not rel.startswith("references/") or not rel.endswith(".md") or ".." in rel.split("/"):
        raise SkillError(f"not a reference file: {rel!r} (use references/<name>.md)")
    p = (skill.path / rel)
    try:
        p.resolve().relative_to(skill.path.resolve())
    except ValueError:
        raise SkillError(f"not a reference file: {rel!r}")
    if not p.is_file():
        raise SkillError(f"{skill.name} has no reference {rel!r}. Available: {', '.join(skill.references) or '(none)'}")
    return p.read_text(encoding="utf-8")


def skill_index(directory: Optional[Path] = None) -> str:
    """A compact Markdown index (name — summary) for the runtime's system prompt."""
    rows = [f"- `{s.name}` — {s.summary}" for s in load_skills(directory).values()]
    return "\n".join(rows)


# Which skill produces which kind of ad — the API's entry points and the studio's buttons.
PRODUCERS = {
    "image_ad": "generating-image-ads",
    "product_photos": "generating-product-photos",
    "ugc_video": "generating-ugc-videos",
    "ad_video": "generating-ad-videos",
    "cartoon_video": "generating-cartoon-videos",
    "clone_video": "cloning-video-ads",
    "campaign": "planning-campaigns",
    "competitor_research": "researching-competitor-ads",
    "own_ads_audit": "analyzing-own-ads",
    "ad_copy": "writing-ad-copy",
    "adapt_formats": "adapting-formats",
    "onboarding": "onboarding-user",
    "setup": "setting-up-media",
}
