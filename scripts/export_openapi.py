"""Write the API's OpenAPI schema to packages/shared/openapi.json.

Run through `pnpm generate`, which also rebuilds the TypeScript types from it.
"""

import json
from pathlib import Path

from kyro_api.main import create_app

TARGET = Path(__file__).resolve().parent.parent / "packages" / "shared" / "openapi.json"


def main() -> None:
    schema = json.dumps(create_app().openapi(), indent=2, ensure_ascii=False)
    TARGET.write_text(schema + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
