"""The skills/ playbooks load, are complete, and reference files are served safely."""
from __future__ import annotations

from pathlib import Path

import pytest

from adpilot.skills import loader

EXPECTED = {
    "adapting-formats", "analyzing-brand", "analyzing-own-ads", "analyzing-products", "cloning-video-ads",
    "generating-ad-videos", "generating-ai-actors", "generating-audio", "generating-cartoon-videos",
    "generating-image-ads", "generating-images", "generating-product-photos", "generating-storyboards",
    "generating-ugc-videos", "generating-videos", "identifying-competitors", "onboarding-user",
    "planning-campaigns", "researching-competitor-ads", "setting-up-media", "writing-ad-copy",
    "writing-video-prompts", "writing-video-scripts",
}


def test_all_23_skills_load():
    skills = loader.load_skills(refresh=True)
    assert set(skills) == EXPECTED and len(skills) == 23
    for s in skills.values():
        assert s.description and s.body.strip()
        assert s.name == s.path.name


def test_scripts_and_references_indexed():
    s = loader.get_skill("researching-competitor-ads")
    assert "build_ledger.py" in s.scripts
    assert loader.get_skill("generating-image-ads").references == ["references/ad-craft.md"]


def test_no_upstream_paths_leak_into_playbooks():
    """The ported playbooks speak AdPilot's workspace, not the upstream CLI's folders/keys file."""
    for sk in Path(loader.SKILLS_DIR).rglob("*.md"):
        text = sk.read_text(encoding="utf-8")
        assert "supercmo-company" not in text, sk
        assert "~/.supercmo" not in text, sk
        assert "python3 " not in text or "run_script" in text or "scripts/" not in text, sk


def test_reference_reader_is_sandboxed():
    s = loader.get_skill("generating-image-ads")
    assert "#" in loader.read_reference(s, "references/ad-craft.md")
    for bad in ("../generating-images/SKILL.md", "SKILL.md", "references/../../../etc/passwd", "scripts/x.py",
                "/etc/passwd", "references/nope.md"):
        with pytest.raises(loader.SkillError):
            loader.read_reference(s, bad)


def test_unknown_skill_and_producers():
    with pytest.raises(loader.SkillError):
        loader.get_skill("does-not-exist")
    for v in loader.PRODUCERS.values():
        assert v in loader.load_skills()
    assert "generating-image-ads" in loader.skill_index()
