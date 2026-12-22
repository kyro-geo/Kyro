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
_MERGE = re.compile(r"/pulls/\d+/merge/?$|/merges/?$|/merge-upstream/?$")
MAX_PAGES = 10  # 1,000 repositories or installations at most.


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
        if _MERGE.search(path) or method == "DELETE":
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

    def user_repositories(self, code: str, installation_id: int) -> list[str]:
        """The repositories of this installation that the signed-in GitHub user may push to, from
        the one-time code GitHub sends with the installation callback. An installation id alone
        could be anyone's, and an installation on a whole organisation reaches repositories a
        member cannot write to: only these may be chosen. The user's token is revoked at once."""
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
        try:
            installations = self._pages("/user/installations", token, "installations")
            if installation_id not in {i.get("id") for i in installations}:
                raise GitHubError("github_not_yours", status=409)
            repositories = self._pages(
                f"/user/installations/{installation_id}/repositories", token, "repositories"
            )
        finally:
            self._revoke(token)
        return sorted(
            r["full_name"] for r in repositories
            if isinstance(r.get("full_name"), str) and valid_repository(r["full_name"])
            and isinstance(r.get("permissions"), dict) and r["permissions"].get("push") is True
        )  # fmt: skip

    def _pages(self, path: str, token: str, key: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for page in range(1, MAX_PAGES + 1):
            found = self._json(self._send("GET", path, token,
                                          params={"per_page": 100, "page": page}))  # fmt: skip
            items = found.get(key, []) if isinstance(found, dict) else []
            out += [item for item in items if isinstance(item, dict)]
            if len(items) < 100:
                break
        return out

    def _revoke(self, token: str) -> None:
        """Ends a user-to-server token. The one DELETE this client sends, to GitHub's own token
        endpoint and never to a repository; a failure is ignored (the token expires anyway)."""
        try:
            self._http.request(
                "DELETE", f"/applications/{quote(self._client_id)}/token",
                auth=(self._client_id, self._client_secret), json={"access_token": token},
            )  # fmt: skip
        except httpx2.HTTPError:
            pass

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
        branch, default = self._branch(repo, token, f"{BRANCH_PREFIX}change-{change_id}")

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
        # Done by an earlier try: the branch already has a commit the default branch lacks.
        compared = self._json(self._send(
            "GET", f"{repo}/compare/{quote(default)}...{quote(branch)}", token))  # fmt: skip
        already = isinstance(compared, dict) and int(compared.get("ahead_by", 0)) > 0
        if not already:
            try:
                changed = apply(text, edits).after
            except ValueError:
                raise GitHubError("github_text_not_found", status=409) from None
            self._write(where, token, branch, default, changed, found["sha"], title)
        return self._pull(repo, repository, token, branch, default, title, body)

    def add_file(
        self,
        installation_id: int,
        repository: str,
        path: str,
        text: str,
        *,
        change_id: str,
        title: str,
        body: str,
    ) -> PullRequest:
        """Adds one new file on a new `kyro/` branch and opens a pull request to the default
        branch (FR-5.4: the pull request holds only the article). A file already at that path is
        never overwritten. Repeating it with the same change finds the same branch and pull
        request."""
        if not valid_repository(repository) or not valid_path(path):
            raise GitHubError("github_bad_target", status=422)
        if not re.fullmatch(r"[0-9a-f]{8,32}", change_id):
            raise GitHubError("github_bad_target", status=422)
        if len(text.encode("utf-8")) > MAX_FILE_BYTES:
            raise GitHubError("github_file_too_large", status=409)
        token = self.token(installation_id, repository)
        repo = f"/repos/{repository}"
        branch, default = self._branch(repo, token, f"{BRANCH_PREFIX}article-{change_id}")
        where = f"{repo}/contents/{quote(path)}"
        found = self._send("GET", where, token, params={"ref": branch})
        if found.status_code == 404:
            self._write(where, token, branch, default, text, None, title)
        else:
            self._json(found)  # Any other failure is GitHub's.
            compared = self._json(self._send(
                "GET", f"{repo}/compare/{quote(default)}...{quote(branch)}", token))  # fmt: skip
            if not (isinstance(compared, dict) and int(compared.get("ahead_by", 0)) > 0):
                raise GitHubError("github_file_exists", status=409)
        return self._pull(repo, repository, token, branch, default, title, body)

    def _branch(self, repo: str, token: str, branch: str) -> tuple[str, str]:
        """Makes (or finds) Kyro's branch from the default branch's head."""
        default = self._json(self._send("GET", repo, token)).get("default_branch")
        if not isinstance(default, str) or not default:
            raise GitHubError("github_bad_answer")
        if branch == default:  # A repository whose default branch is ours: never write to it.
            raise GitHubError("github_default_branch", status=409)
        head = self._json(self._send("GET", f"{repo}/git/ref/heads/{quote(default)}", token))
        sha = head.get("object", {}).get("sha") if isinstance(head, dict) else None
        if not isinstance(sha, str):
            raise GitHubError("github_bad_answer")
        made = self._send("POST", f"{repo}/git/refs", token,
                          json={"ref": f"refs/heads/{branch}", "sha": sha})  # fmt: skip
        if made.status_code == 422:  # The branch may exist from an earlier try: make sure.
            self._json(self._send("GET", f"{repo}/git/ref/heads/{quote(branch)}", token))
        elif made.status_code != 201:
            self._json(made, 201)
        return branch, default

    def _pull(
        self, repo: str, repository: str, token: str, branch: str, default: str, title: str,
        body: str,
    ) -> PullRequest:  # fmt: skip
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
        self,
        where: str,
        token: str,
        branch: str,
        default: str,
        text: str,
        sha: str | None,
        title: str,
    ) -> None:
        """Writes one file on Kyro's branch only; without `sha` it creates the file."""
        if branch == default or not branch.startswith(BRANCH_PREFIX):
            raise GitHubError("github_default_branch", status=409)
        payload = {"message": title, "branch": branch,
                   "content": base64.b64encode(text.encode("utf-8")).decode("ascii")}  # fmt: skip
        if sha is not None:
            payload["sha"] = sha
        self._json(self._send("PUT", where, token, json=payload), 200, 201)
