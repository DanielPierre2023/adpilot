"""Runtime configuration and brand loading.

All secrets come from the environment (never hard-coded, never read from the
brand files). Providers are chosen by name so you can run fully offline
(``echo`` / template renderers) or wire in OpenAI/Anthropic/Meta/etc. by setting
env vars — no code change required.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import yaml

from .models import BrandColor, BrandProfile

# Load a .env file if present (optional dependency).
try:  # pragma: no cover - convenience only
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover
    pass


ROOT = Path(__file__).resolve().parent.parent


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


@dataclass
class Settings:
    # provider selection ---------------------------------------------------- #
    llm_provider: str = field(default_factory=lambda: _env("ADPILOT_LLM_PROVIDER", "echo"))
    # ordered fallback chain, e.g. "anthropic,openai,gemini,openrouter"
    llm_chain: str = field(default_factory=lambda: _env("ADPILOT_LLM_CHAIN", ""))
    # "auto" = use OpenAI images whenever an OpenAI key is available; "none" to disable.
    image_provider: str = field(default_factory=lambda: _env("ADPILOT_IMAGE_PROVIDER", "auto"))
    video_provider: str = field(default_factory=lambda: _env("ADPILOT_VIDEO_PROVIDER", "template"))

    # model names (used when a real provider is selected) ------------------- #
    openai_model: str = field(default_factory=lambda: _env("ADPILOT_OPENAI_MODEL", "gpt-6-luna"))
    # Creative direction runs on Claude Sonnet 5.5; cheap extraction (brand analysis,
    # section reading) on Claude Haiku 5.5. Both verified against Anthropic's model list.
    anthropic_model: str = field(default_factory=lambda: _env("ADPILOT_ANTHROPIC_MODEL", "claude-sonnet-5-5"))
    anthropic_fast_model: str = field(default_factory=lambda: _env("ADPILOT_ANTHROPIC_FAST_MODEL", "claude-haiku-5-5"))
    # The Agent's Maxim tier (adpilot/agent): a stronger model with larger caps, one credit per exchange.
    agent_maxim_model: str = field(default_factory=lambda: _env("ADPILOT_AGENT_MAXIM_MODEL", "claude-opus-5-6"))
    # Gemini: the stable 3.8 Flash text model and Nano Banana 2 (3.1 Flash Image).
    gemini_model: str = field(default_factory=lambda: _env("ADPILOT_GEMINI_MODEL", "gemini-3.8-flash"))
    openrouter_model: str = field(default_factory=lambda: _env("ADPILOT_OPENROUTER_MODEL", "openai/gpt-6-luna"))
    openai_image_model: str = field(default_factory=lambda: _env("ADPILOT_OPENAI_IMAGE_MODEL", "gpt-image-2.6-sunburst"))
    gemini_image_model: str = field(default_factory=lambda: _env("ADPILOT_GEMINI_IMAGE_MODEL", "gemini-3.1-flash-image"))

    # keys (read lazily by providers; kept here only for presence checks) ---- #
    openai_api_key: str = field(default_factory=lambda: _env("OPENAI_API_KEY"))
    anthropic_api_key: str = field(default_factory=lambda: _env("ANTHROPIC_API_KEY"))

    # persistence ----------------------------------------------------------- #
    store_backend: str = field(default_factory=lambda: _env("ADPILOT_STORE", "json"))  # json | convex
    convex_url: str = field(default_factory=lambda: _env("CONVEX_URL"))

    # paths ----------------------------------------------------------------- #
    data_dir: Path = field(default_factory=lambda: Path(_env("ADPILOT_DATA_DIR", str(ROOT / "data"))))
    out_dir: Path = field(default_factory=lambda: Path(_env("ADPILOT_OUT_DIR", str(ROOT / "samples"))))
    brands_file: Path = field(default_factory=lambda: Path(_env("ADPILOT_BRANDS_FILE", str(ROOT / "brands.yaml"))))

    # spend safety rails (see platforms/base.py) ---------------------------- #
    max_daily_budget: float = field(default_factory=lambda: _env_float("ADPILOT_MAX_DAILY_BUDGET", 50.0))
    max_total_budget: float = field(default_factory=lambda: _env_float("ADPILOT_MAX_TOTAL_BUDGET", 500.0))
    live_confirmation_token: str = field(default_factory=lambda: _env("ADPILOT_LIVE_CONFIRM", ""))

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.out_dir.mkdir(parents=True, exist_ok=True)


_settings: Optional[Settings] = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
        _settings.ensure_dirs()
    return _settings


# --------------------------------------------------------------------------- #
# Brand config loading
# --------------------------------------------------------------------------- #
def _brand_from_dict(slug: str, raw: dict) -> BrandProfile:
    colors = [BrandColor(**c) if isinstance(c, dict) else BrandColor(hex=c) for c in raw.get("colors", [])]
    data = {**raw, "slug": slug, "colors": colors}
    return BrandProfile(**data)


def load_brands(path: Optional[Path] = None, include_store: bool = True,
                account_id: Optional[str] = None) -> dict[str, BrandProfile]:
    """All brands for one account: the ``brands.yaml`` seed overlaid with the brands
    this account added at runtime. The seed belongs to the house workspace (``default``,
    also what the CLI and tests without a request see); a customer tenant starts with
    no brands, so its studio opens on the onboarding flow and never on the operator's
    own brands. Store brands are tenant-scoped by ``account_id`` so one subscriber never
    sees another's. Stored brands win on slug conflict. Store access is best-effort: if
    the DB is unavailable, the yaml seed is still returned (house workspace only)."""
    settings = get_settings()
    path = path or settings.brands_file
    out: dict[str, BrandProfile] = {}
    if account_id is None:
        from .request_ctx import get_account

        effective = get_account()
    else:
        effective = account_id
    house = (effective or "default").strip().lower() == "default"
    if house and path.exists():
        with open(path, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
        brands = raw.get("brands", raw)
        for slug, spec in brands.items():
            out[slug] = _brand_from_dict(slug, spec)
    if include_store:
        try:
            from .store import get_store

            for b in get_store().list_brands(account_id=account_id):
                out[b.slug] = b
        except Exception:
            pass  # no DB / offline — yaml seed is enough
    return out


def get_brand(slug: str, account_id: Optional[str] = None) -> BrandProfile:
    brands = load_brands(account_id=account_id)
    if slug not in brands:
        raise KeyError(f"Unknown brand '{slug}'. Known: {', '.join(brands) or '(none)'}")
    return brands[slug]
