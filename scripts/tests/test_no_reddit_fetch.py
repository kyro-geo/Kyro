"""No code may request Reddit (BR-16, BR-39, FR-7.6, ADR-12, D-012, Phase 11 exit check).

Off-Site reads Reddit threads only from the citations in Kyro's own stored answers. This test
fails if any shipped code names a Reddit address with a scheme or host to call, imports a Reddit
client, or lists one as a dependency. The bare domains that sort cited addresses into the Reddit
panel are allowed in one place only, `kyro_api/offsite/sources.py`, which makes no request.

The crawler, the only part of Kyro that fetches addresses it did not choose itself, also refuses
Reddit at run time, redirects included (`apps/api/tests/test_network.py`).
"""

import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CODE = [ROOT / "apps", ROOT / "packages" / "shared" / "src", ROOT / "infra", ROOT / "scripts",
        ROOT / "supabase", ROOT / ".github"]  # fmt: skip
SUFFIXES = {".py", ".ts", ".tsx", ".js", ".mjs", ".cjs", ".json", ".yml", ".yaml", ".toml",
            ".sql", ".sh", ".ps1", ".dockerfile"}  # fmt: skip
SKIP_PARTS = {"node_modules", ".next", "tests", "e2e", "test-results", "__pycache__", ".venv"}
ALLOWED = {ROOT / "apps" / "api" / "kyro_api" / "offsite" / "sources.py"}

# Any mention of a Reddit host, with or without a scheme, and the "reddit.com" string literal.
_HOST = re.compile(r"(?i)(?<![\w-])(?:[\w-]+\.)*(?:reddit\.com|redd\.it|redditmedia\.com|"
                   r"redditstatic\.com|redditinc\.com|reddit\.app\.link)\b")  # fmt: skip
# Reddit client libraries in Python and JavaScript.
_CLIENTS = re.compile(r"(?i)\b(?:a?sync)?praw(?:core)?\b|\bsnoowrap\b|\breddit-?api\b|"
                      r"\bredditwarp\b|\bpmaw\b|\bpsaw\b")  # fmt: skip
_CLIENT_NAMES = {"praw", "asyncpraw", "prawcore", "asyncprawcore", "snoowrap", "reddit",
                 "redditwarp", "pmaw", "psaw", "reddit-api", "snoots"}  # fmt: skip


def _shipped() -> list[Path]:
    files = []
    for top in CODE:
        for path in top.rglob("*"):
            if ((path.suffix in SUFFIXES or path.name == "Dockerfile") and path.is_file()
                    and not SKIP_PARTS & set(path.relative_to(ROOT).parts)):  # fmt: skip
                files.append(path)
    return files


def test_no_shipped_code_names_a_reddit_host_or_client() -> None:
    files = _shipped()
    assert len(files) > 100  # The scan really reads the code.
    found = []
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        if path == ROOT / "packages" / "shared" / "openapi.json":
            text = json.dumps(json.loads(text)["paths"])  # Descriptions may name Reddit.
        if path not in ALLOWED and _HOST.search(text):
            found.append(f"{path.relative_to(ROOT)}: {_HOST.search(text).group(0)}")  # type: ignore[union-attr]
        if _CLIENTS.search(text):
            found.append(f"{path.relative_to(ROOT)}: {_CLIENTS.search(text).group(0)}")  # type: ignore[union-attr]
    assert found == []


def test_the_allowed_file_only_matches_addresses() -> None:
    """sources.py may hold the domains as data, never a request or a scheme."""
    for path in ALLOWED:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"(?i)https?://[^\s\"']*reddit", text)
        imports = re.findall(r"(?m)^\s*(?:import|from)\s+([\w.]+)", text)
        assert all(i.split(".")[0] in {"dataclasses", "typing", "urllib"} for i in imports), imports
        assert "urllib.request" not in text and "Fetcher" not in text


def _names(requirements: list[str]) -> set[str]:
    return {re.split(r"[\s<>=!~\[;]", r.strip(), maxsplit=1)[0].lower() for r in requirements}


def test_no_reddit_client_is_a_dependency() -> None:
    for pyproject in [ROOT / "pyproject.toml", *ROOT.glob("apps/*/pyproject.toml")]:
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        project = data.get("project", {})
        wanted = list(project.get("dependencies", []))
        for group in [*project.get("optional-dependencies", {}).values(),
                      *data.get("dependency-groups", {}).values()]:  # fmt: skip
            wanted += [g for g in group if isinstance(g, str)]
        assert not _names(wanted) & _CLIENT_NAMES, pyproject
    lock = (ROOT / "uv.lock").read_text(encoding="utf-8")
    locked = set(re.findall(r'^name = "([^"]+)"', lock, re.M))
    assert not locked & _CLIENT_NAMES
    for package in [ROOT / "package.json", *ROOT.glob("apps/*/package.json"),
                    *ROOT.glob("packages/*/package.json")]:  # fmt: skip
        data = json.loads(package.read_text(encoding="utf-8"))
        names = {n.lower() for key in ("dependencies", "devDependencies", "optionalDependencies")
                 for n in data.get(key, {})}  # fmt: skip
        assert not names & _CLIENT_NAMES, package
    pnpm_lock = ROOT / "pnpm-lock.yaml"
    if pnpm_lock.exists():
        locked_js = re.findall(r"(?m)^\s+'?/?(@?[\w./-]+?)@\d", pnpm_lock.read_text("utf-8"))
        assert not {n.lower() for n in locked_js} & _CLIENT_NAMES


def test_the_scan_would_catch_a_reddit_request(tmp_path: Path) -> None:
    """The patterns find the ways a request would be written."""
    for line in ('httpx.get("https://www.reddit.com/r/x.json")', "fetch('https://oauth.reddit.com')",
                 'url = "old.reddit.com/r/lahore"', "import praw", "from asyncpraw import Reddit",
                 'import Snoowrap from "snoowrap"', "https://redd.it/abc"):  # fmt: skip
        assert _HOST.search(line) or _CLIENTS.search(line), line
    assert not _HOST.search("subreddit = 'r/lahore'")
    assert not _HOST.search("Reddit threads cited by AI")
