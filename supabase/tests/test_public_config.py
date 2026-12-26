"""The public site's saved copy of the plans and the scoring method (D-132).

The web app shows it when the API cannot be reached. It must say exactly what the API says from the
migrations, so a price change that forgets the copy fails here. To write it again after a change:

    UPDATE_PUBLIC_CONFIG=1 uv run pytest supabase/tests/test_public_config.py
    pnpm exec prettier --write apps/web/lib/public-config.json
"""

import json
import os
from pathlib import Path

from fastapi.testclient import TestClient

COPY = Path(__file__).parents[2] / "apps" / "web" / "lib" / "public-config.json"


def test_the_saved_copy_is_what_the_api_answers(api: TestClient) -> None:
    now = {"catalog": api.get("/api/plans").json(), "method": api.get("/api/method").json()}
    assert now["catalog"]["plans"], "the plans configuration is empty"
    if os.environ.get("UPDATE_PUBLIC_CONFIG"):
        COPY.write_text(json.dumps(now, indent=2) + "\n", encoding="utf-8", newline="\n")
    assert json.loads(COPY.read_text(encoding="utf-8")) == now
