"""Jinja2 setup.

Shared layout lives in `app/templates/`. Each feature keeps its own templates in
`app/features/<feature>/templates/<feature>/`, which are discovered here — so a
new feature needs no wiring, and template names stay namespaced by feature
(`items/today.html`).
"""

from pathlib import Path

from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader

APP_DIR = Path(__file__).resolve().parent.parent
SHARED_TEMPLATES = APP_DIR / "templates"
FEATURE_TEMPLATES = sorted((APP_DIR / "features").glob("*/templates"))

templates = Jinja2Templates(directory=str(SHARED_TEMPLATES))
templates.env.loader = ChoiceLoader(
    [FileSystemLoader(str(path)) for path in [SHARED_TEMPLATES, *FEATURE_TEMPLATES]]
)
