"""Pull requests with change sets through the GitHub App (FR-4.6, API-11, BR-15, D-065).

1. POST /api/brands/{id}/github/connect gives the App's install URL with a single-use state.
2. GitHub sends the customer back to the web app, which posts the state, the installation id and
   GitHub's one-time user code to POST /api/github/callback with the customer's own session. The
   state must be theirs and unused, and the code must show that their GitHub user can reach the
   installation.
3. GET .../github/repositories lists the repositories saved at the callback, those the customer's
   own GitHub user can push to; PUT .../github chooses one of them.
4. POST .../change-sets/{id}/pull-request opens the pull request. Kyro never merges it.
"""

import hashlib
import secrets
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from kyro_api.auth import CurrentUser
from kyro_api.brands import Input, OwnBrand, limits
from kyro_api.db import Database
from kyro_api.errors import problem, responses
from kyro_api.improve.export import blocks
from kyro_api.improve.github import GitHubApp, GitHubError, valid_path, valid_repository
from kyro_api.settings import Settings, get_settings

router = APIRouter(tags=["improve"])
FEATURE = "export"
OPEN_STATES = 5


def get_github(settings: Annotated[Settings, Depends(get_settings)]) -> GitHubApp | None:
    """None until the team has registered the App (Q-006)."""
    key = settings.github_app_private_key.get_secret_value()
    secret = settings.github_app_client_secret.get_secret_value()
    if not (settings.github_app_id and settings.github_app_slug and key
            and settings.github_app_client_id and secret):  # fmt: skip
        return None
    return GitHubApp(settings.github_app_id, key, settings.github_app_slug,
                     settings.github_app_client_id, secret)  # fmt: skip


GitHub = Annotated[GitHubApp | None, Depends(get_github)]


def _require(github: GitHubApp | None) -> GitHubApp:
    if github is None:
        raise problem(503, "github_unavailable", "Pull requests are not switched on yet.")
    return github


def _hash(state: str) -> bytes:
    return hashlib.sha256(state.encode()).digest()


def _failed(error: GitHubError) -> Exception:
    return problem(error.status, error.code, "GitHub refused this. Check the repository and path.")


class GitHubStatus(BaseModel):
    available: bool  # False until the team has registered the App.
    allowed: bool
    connected: bool
    repository: str | None


class InstallUrl(BaseModel):
    url: str


class CallbackBody(Input):
    state: str = Field(min_length=20, max_length=200)
    installation_id: int = Field(gt=0)
    code: str = Field(min_length=1, max_length=200)


class RepositoryChoice(Input):
    repository: str = Field(min_length=3, max_length=141)


class PullRequestBody(Input):
    path: str = Field(min_length=1, max_length=300)  # The page's file in the repository.


class PullRequestOut(BaseModel):
    url: str
    branch: str
    base: str


def _connection(connection: Database, brand_id: UUID) -> tuple[int, str | None] | None:
    row = connection.execute(
        "select installation_id, repository from github_connections where brand_id = %s",
        (brand_id,),
    ).fetchone()
    return (int(row[0]), row[1]) if row else None


@router.get("/api/brands/{brand_id}/github", operation_id="getGitHubStatus",
            responses=responses(401, 403, 404))  # fmt: skip
def get_status(
    brand: OwnBrand, user: CurrentUser, connection: Database, github: GitHub
) -> GitHubStatus:
    found = _connection(connection, brand.id)
    return GitHubStatus(
        available=github is not None, allowed=limits(connection, user).allows(FEATURE),
        connected=found is not None, repository=found[1] if found else None,
    )  # fmt: skip


@router.post("/api/brands/{brand_id}/github/connect", operation_id="startGitHubInstall",
             responses=responses(401, 402, 403, 404, 429, 503))  # fmt: skip
def start_install(
    brand: OwnBrand, user: CurrentUser, connection: Database, github: GitHub
) -> InstallUrl:
    limits(connection, user).require(FEATURE)
    app = _require(github)
    state = secrets.token_urlsafe(32)
    with connection.transaction():
        connection.execute("select 1 from brands where id = %s for update", (brand.id,))
        row = connection.execute(
            "select count(*) from oauth_states where brand_id = %s and provider = 'github' "
            "and used_at is null and expires_at > now()",
            (brand.id,),
        ).fetchone()
        if row and row[0] >= OPEN_STATES:
            raise problem(429, "too_many_attempts", "Finish the GitHub window you opened first.")
        connection.execute(
            "insert into oauth_states (state_hash, user_id, brand_id, provider) "
            "values (%s, %s, %s, 'github')",
            (_hash(state), user, brand.id),
        )
    return InstallUrl(url=app.install_url(state))


@router.post("/api/github/callback", operation_id="finishGitHubInstall",
             responses=responses(400, 401, 402, 403, 404, 409, 502, 503))  # fmt: skip
def finish_install(
    body: CallbackBody, user: CurrentUser, connection: Database, github: GitHub
) -> GitHubStatus:
    # Used up first, so a replayed or raced callback finds nothing (CSRF).
    row = connection.execute(
        "update oauth_states set used_at = now() where state_hash = %s and user_id = %s "
        "and provider = 'github' and used_at is null and expires_at > now() "
        "returning brand_id",
        (_hash(body.state), user),
    ).fetchone()
    if row is None:
        raise problem(400, "github_state_invalid", "This GitHub window has expired. Try again.")
    brand_id: UUID = row[0]
    own = connection.execute(
        "select 1 from brands where id = %s and user_id = %s and archived_at is null",
        (brand_id, user),
    ).fetchone()
    if own is None:
        raise problem(404, "brand_not_found", "We can't find this brand.")
    limits(connection, user).require(FEATURE)
    app = _require(github)
    try:
        allowed = app.user_repositories(body.code, body.installation_id)
        app.installation(body.installation_id)
    except GitHubError as error:
        raise _failed(error) from None
    # The customer picked the repositories on GitHub. With one, there is nothing left to choose.
    only = allowed[0] if len(allowed) == 1 else None
    connection.execute(
        "insert into github_connections (brand_id, installation_id, repositories, repository) "
        "values (%s, %s, %s, %s) on conflict (brand_id) do update set "
        "installation_id = excluded.installation_id, repositories = excluded.repositories, "
        "repository = excluded.repository, connected_at = now()",
        (brand_id, body.installation_id, allowed, only),
    )
    return GitHubStatus(available=True, allowed=True, connected=True, repository=only)


@router.get("/api/brands/{brand_id}/github/repositories", operation_id="listGitHubRepositories",
            responses=responses(401, 402, 403, 404, 409, 502, 503))  # fmt: skip
def list_repositories(brand: OwnBrand, user: CurrentUser, connection: Database) -> list[str]:
    """The repositories the customer's own GitHub user could push to when they connected."""
    limits(connection, user).require(FEATURE)
    row = connection.execute(
        "select repositories from github_connections where brand_id = %s", (brand.id,)
    ).fetchone()
    if row is None:
        raise problem(409, "github_not_connected", "Connect GitHub first.")
    return list(row[0])


@router.put("/api/brands/{brand_id}/github", operation_id="chooseGitHubRepository",
            responses=responses(401, 402, 403, 404, 409, 422, 502, 503))  # fmt: skip
def choose_repository(
    body: RepositoryChoice, brand: OwnBrand, user: CurrentUser, connection: Database,
    github: GitHub,
) -> GitHubStatus:  # fmt: skip
    if not valid_repository(body.repository):
        raise problem(422, "github_bad_target", "That is not a repository name.")
    _require(github)
    if body.repository not in list_repositories(brand, user, connection):
        raise problem(409, "github_not_installed", "The Kyro app cannot reach that repository.")
    connection.execute(
        "update github_connections set repository = %s where brand_id = %s",
        (body.repository, brand.id),
    )
    return GitHubStatus(available=True, allowed=True, connected=True, repository=body.repository)


@router.delete("/api/brands/{brand_id}/github", status_code=204,
               operation_id="disconnectGitHub", responses=responses(401, 403, 404))  # fmt: skip
def disconnect(brand: OwnBrand, connection: Database) -> None:
    """Forgets the installation here; the customer removes the App on GitHub themselves."""
    connection.execute("delete from github_connections where brand_id = %s", (brand.id,))


@router.post("/api/brands/{brand_id}/change-sets/{change_set_id}/pull-request",
             operation_id="openPullRequest",
             responses=responses(401, 402, 403, 404, 409, 422, 502, 503))  # fmt: skip
def open_pull_request(
    change_set_id: UUID, body: PullRequestBody, brand: OwnBrand, user: CurrentUser,
    connection: Database, github: GitHub,
) -> PullRequestOut:  # fmt: skip
    """A pull request with the change set on a new `kyro/` branch. The customer reviews and
    merges it on GitHub; Kyro never does."""
    limits(connection, user).require(FEATURE)
    app = _require(github)
    if not valid_path(body.path):
        raise problem(422, "github_bad_target", "That is not a file path in the repository.")
    found = _connection(connection, brand.id)
    if found is None or found[1] is None:
        raise problem(409, "github_not_connected", "Connect GitHub and choose a repository.")
    change, _ = blocks(connection, brand.id, change_set_id)  # 404, or 409 if the page changed.
    edits = [
        (original, final)
        for original, final in connection.execute(
            "select original, final_text from edits where change_set_id = %s order by position, id",
            (change_set_id,),
        )
    ]
    if any(not original.strip() for original, _ in edits):
        raise problem(
            409, "github_new_text",
            "This change adds new text, which has no place in your file yet. Download it and "
            "paste it where it belongs.",
        )  # fmt: skip
    name = " ".join(str(change[4] or change[5] or "a page").split())
    title = f"Kyro: suggested changes for {name}"[:120]
    text = ("Suggested by Kyro from your accepted edits. Review the diff, then merge it yourself "
            "if you agree. Kyro never merges or publishes.")  # fmt: skip
    try:
        pull = app.open_pull_request(
            found[0], found[1], body.path, edits, change_id=change_set_id.hex[:16], title=title,
            body=text,
        )  # fmt: skip
    except GitHubError as error:
        raise _failed(error) from None
    connection.execute(
        "update change_sets set export_kind = 'pull_request', export_ref = %s, "
        "exported_at = coalesce(exported_at, now()) where id = %s",
        (pull.url, change_set_id),
    )
    return PullRequestOut(url=pull.url, branch=pull.branch, base=pull.base)
