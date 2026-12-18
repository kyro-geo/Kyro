"""The GitHub App that opens a pull request with a change set (FR-4.6, BR-15, S-9, D-065).

Kyro never publishes. This client can do exactly four writes, all on a branch it creates:
create the branch `kyro/change-<id>` from the head of the default branch, update one file on
that branch, and open a pull request from it to the default branch (or find the one already
open). It has no call that merges, deletes, or writes to the default branch: every write is
checked against the default branch before it is sent, and the merge endpoints are refused
outright. The installation token is asked for with contents and pull requests only, on the one
repository the customer picked.

File text is data. It is decoded, edited with plain string replacement and sent back; nothing in
it runs.
"""

import base64
import re
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import httpx2
import jwt

from kyro_api.improve.export import apply

API = "https://api.github.com"
TIMEOUT = httpx2.Timeout(15.0, connect=5.0)
MAX_FILE_BYTES = 1_000_000
BRANCH_PREFIX = "kyro/"
_REPOSITORY = re.compile(r"^[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}$")
_PATH = re.compile(r"^(?!/)(?!.*(?:^|/)\.\.(?:/|$))[A-Za-z0-9._/ -]{1,300}$")
PERMISSIONS = {"contents": "write", "pull_requests": "write"}


class GitHubError(Exception):
    """A failure safe to show: `code` is ours, never GitHub's text."""

    def __init__(self, code: str, *, status: int = 502) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


@dataclass(frozen=True)
class PullRequest:
    url: str
    number: int
    branch: str
    base: str
    created: bool  # False when the pull request was already open.


def valid_repository(name: str) -> bool:
    return bool(_REPOSITORY.match(name)) and not name.endswith((".", ".git"))


def valid_path(path: str) -> bool:
    return bool(_PATH.match(path)) and "//" not in path


class GitHubApp:
    def __init__(
        self,
        app_id: str,
        private_key: str,
        slug: str,
        client_id: str,
        client_secret: str,
        *,
        transport: httpx2.BaseTransport | None = None,
    ) -> None:
        self.app_id = app_id
        self._key = private_key
        self.slug = slug
        self._client_id = client_id
        self._client_secret = client_secret
        self._http = httpx2.Client(
            base_url=API, timeout=TIMEOUT, transport=transport, trust_env=False,
            headers={"Accept": "application/vnd.github+json",
                     "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "Kyro"},
        )  # fmt: skip

    def __repr__(self) -> str:  # Never print the key.
        return f"GitHubApp(app_id={self.app_id!r})"

    def install_url(self, state: str) -> str:
        return f"https://github.com/apps/{quote(self.slug)}/installations/new?state={quote(state)}"

    # Requests ----------------------------------------------------------------------------------

    def _app_token(self) -> str:
        now = int(time.time())
        claims = {"iat": now - 60, "exp": now + 540, "iss": self.app_id}
        return jwt.encode(claims, self._key, algorithm="RS256")

    def _send(self, method: str, path: str, token: str, **kwargs: Any) -> httpx2.Response:
        if "/merge" in path or method == "DELETE":
            raise GitHubError("github_refused_call", status=500)  # Never merge or delete.
        try:
            response = self._http.request(
                method, path, headers={"Authorization": f"Bearer {token}"}, **kwargs
            )
        except httpx2.HTTPError:
            raise GitHubError("github_unreachable") from None
        return response

    def _json(self, response: httpx2.Response, *ok: int) -> Any:
        if response.status_code not in (ok or (200,)):
            status = response.status_code
            if status in (401, 403):
                raise GitHubError("github_access_denied", status=409)
            if status == 404:
                raise GitHubError("github_not_found", status=409)
            if status == 429 or status >= 500:
                raise GitHubError("github_error")
            raise GitHubError("github_refused_request", status=409)
        try:
            return response.json()
        except ValueError:
            raise GitHubError("github_bad_answer") from None

    # The installation --------------------------------------------------------------------------

    def user_installations(self, code: str) -> set[int]:
        """The installations the signed-in GitHub user can reach, from the one-time code GitHub
        sends with the installation callback. This proves the installation is theirs: an
        installation id alone could be anyone's."""
        try:
            answer = self._http.post(
                "https://github.com/login/oauth/access_token",
                data={"client_id": self._client_id, "client_secret": self._client_secret,
                      "code": code},
                headers={"Accept": "application/json"},
            )  # fmt: skip
        except httpx2.HTTPError:
            raise GitHubError("github_unreachable") from None
        token = self._json(answer).get("access_token")
        if not isinstance(token, str) or not token:
            raise GitHubError("github_code_invalid", status=409)
        found = self._json(self._send("GET", "/user/installations", token,
                                      params={"per_page": 100}))  # fmt: skip
        return {
            i["id"] for i in found.get("installations", [])
            if isinstance(i, dict) and isinstance(i.get("id"), int)
        }  # fmt: skip

    def installation(self, installation_id: int) -> dict[str, Any]:
        """The installation, checked with the app's own token. Raises when it does not exist."""
        found = self._json(self._send("GET", f"/app/installations/{installation_id}",
                                      self._app_token()))  # fmt: skip
        if not isinstance(found, dict) or found.get("id") != installation_id:
            raise GitHubError("github_bad_answer")
        return found

    def token(self, installation_id: int, repository: str | None = None) -> str:
        """A one-hour token with contents and pull requests only, on one repository if named."""
        body: dict[str, Any] = {"permissions": PERMISSIONS}
        if repository:
            body["repositories"] = [repository.split("/", 1)[1]]
        found = self._json(
            self._send("POST", f"/app/installations/{installation_id}/access_tokens",
                       self._app_token(), json=body),
            201,
        )  # fmt: skip
        token = found.get("token") if isinstance(found, dict) else None
        if not isinstance(token, str) or not token:
            raise GitHubError("github_bad_answer")
        return token

    def repositories(self, installation_id: int) -> list[str]:
        token = self.token(installation_id)
        found = self._json(self._send("GET", "/installation/repositories", token,
                                      params={"per_page": 100}))  # fmt: skip
        return sorted(
            r["full_name"] for r in found.get("repositories", []) if isinstance(r, dict)
            and isinstance(r.get("full_name"), str)
        )  # fmt: skip

    # The pull request --------------------------------------------------------------------------

    def open_pull_request(
        self,
        installation_id: int,
        repository: str,
        path: str,
        edits: list[tuple[str, str]],
        *,
        change_id: str,
        title: str,
        body: str,
    ) -> PullRequest:
        """Applies the edits to one file on a new `kyro/` branch and opens a pull request to the
        default branch. Repeating it with the same change finds the same branch and pull request.
        """
        if not valid_repository(repository) or not valid_path(path):
            raise GitHubError("github_bad_target", status=422)
        if not re.fullmatch(r"[0-9a-f]{8,32}", change_id):
            raise GitHubError("github_bad_target", status=422)
        token = self.token(installation_id, repository)
        repo = f"/repos/{repository}"
        default = self._json(self._send("GET", repo, token)).get("default_branch")
        if not isinstance(default, str) or not default:
            raise GitHubError("github_bad_answer")
        branch = f"{BRANCH_PREFIX}change-{change_id}"
        if branch == default:  # A repository whose default branch is ours: never write to it.
            raise GitHubError("github_default_branch", status=409)

        head = self._json(self._send("GET", f"{repo}/git/ref/heads/{quote(default)}", token))
        sha = head.get("object", {}).get("sha") if isinstance(head, dict) else None
        if not isinstance(sha, str):
            raise GitHubError("github_bad_answer")
        made = self._send("POST", f"{repo}/git/refs", token,
                          json={"ref": f"refs/heads/{branch}", "sha": sha})  # fmt: skip
        if made.status_code not in (201, 422):  # 422: the branch exists from an earlier try.
            self._json(made, 201)

        where = f"{repo}/contents/{quote(path)}"
        found = self._json(self._send("GET", where, token, params={"ref": branch}))
        if not isinstance(found, dict) or found.get("type") != "file":
            raise GitHubError("github_not_a_file", status=409)
        if int(found.get("size", 0)) > MAX_FILE_BYTES or found.get("encoding") != "base64":
            raise GitHubError("github_file_too_large", status=409)
        try:
            text = base64.b64decode(found["content"]).decode("utf-8")
        except (ValueError, KeyError):
            raise GitHubError("github_not_text", status=409) from None
        already = all(final in text for _, final in edits)
        if not already:
            try:
                changed = apply(text, edits).after
            except ValueError:
                raise GitHubError("github_text_not_found", status=409) from None
            self._write(where, token, branch, default, changed, found["sha"], title)

        owner = repository.split("/")[0]
        pulls = self._json(self._send("GET", f"{repo}/pulls", token, params={
            "head": f"{owner}:{branch}", "base": default, "state": "open"}))  # fmt: skip
        if isinstance(pulls, list) and pulls:
            return PullRequest(pulls[0]["html_url"], pulls[0]["number"], branch, default, False)
        opened = self._json(self._send("POST", f"{repo}/pulls", token, json={
            "title": title, "head": branch, "base": default, "body": body, "draft": False,
            "maintainer_can_modify": True}), 201)  # fmt: skip
        return PullRequest(opened["html_url"], opened["number"], branch, default, True)

    def _write(
        self, where: str, token: str, branch: str, default: str, text: str, sha: str, title: str
    ) -> None:
        if branch == default or not branch.startswith(BRANCH_PREFIX):
            raise GitHubError("github_default_branch", status=409)
        self._json(
            self._send("PUT", where, token, json={
                "message": title, "branch": branch, "sha": sha,
                "content": base64.b64encode(text.encode("utf-8")).decode("ascii")}),
            200, 201,
        )  # fmt: skip
