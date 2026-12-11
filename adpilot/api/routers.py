"""The feature routers mounted on the app — ONE list, so a track adds exactly one line.

Each router lives in its own module ``adpilot/api/routes_<name>.py``, is built with
``deps.new_router(...)`` (deny-by-default: routes without an explicit guard need the
editor role) and registers any public paths at import time with
``deps.register_public_path``. ``app.py`` includes every router listed here, in
order, after its own routes.
"""
from __future__ import annotations

ROUTERS: list = []
