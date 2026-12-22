"""The project guide (CLAUDE.md) tells every agent which vendored skills to use. This
keeps that claim true: each named skill exists under .claude/skills with a SKILL.md,
the licenses are in place, and the notices file lists every vendored skill."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".claude" / "skills"
GUIDE = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
NOTICES = (ROOT / ".claude" / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")


def _named_in_guide() -> set[str]:
    section = GUIDE.split("## Capabilities wired into this project", 1)[1].split("## Engineering standards", 1)[0]
    table = section.split("| When you're…", 1)[1]
    return set(re.findall(r"`([a-z][a-z0-9-]+)`", table))


def test_every_skill_the_guide_names_is_vendored_with_a_skill_md():
    names = _named_in_guide()
    assert len(names) >= 21, names
    missing = sorted(n for n in names if not (SKILLS / n / "SKILL.md").is_file())
    assert not missing, f"CLAUDE.md names skills that are not vendored: {missing}"
    for n in names:                              # a real skill: front matter with its own name
        head = (SKILLS / n / "SKILL.md").read_text(encoding="utf-8")[:600]
        assert head.startswith("---") and re.search(rf'^name: ["\']?{re.escape(n)}["\']?\s*$', head, re.M), n


def test_every_vendored_skill_is_in_the_notices_with_a_license_file():
    vendored = sorted(p.name for p in SKILLS.iterdir() if (p / "SKILL.md").is_file())
    assert vendored, "no vendored skills"
    for n in vendored:
        assert n in NOTICES, f"{n} is vendored but not listed in .claude/THIRD_PARTY_NOTICES.md"
    for lic in ("obra_superpowers_LICENSE", "anthropics_skills_LICENSE-Apache-2.0.txt",
                "cloudflare_security-audit-skill_LICENSE"):
        path = ROOT / ".claude" / "licenses" / lic
        assert path.is_file() and path.stat().st_size > 500, lic
        assert lic in NOTICES, lic


def test_vendored_skills_carry_no_caches_secrets_or_big_binaries():
    for p in SKILLS.rglob("*"):
        if p.is_dir():
            assert p.name != "__pycache__", p
            continue
        assert p.suffix not in (".pyc", ".pyo") and not p.name.startswith(".env"), p
        assert p.stat().st_size < 600_000, f"{p} is larger than a text skill should be"


def test_the_container_does_not_ship_the_skills():
    docker = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert ".claude" not in docker
