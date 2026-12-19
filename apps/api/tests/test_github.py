"""The GitHub App client against a recorded fake GitHub (FR-4.6, BR-15, D-065): a pull request
from a `kyro/` branch, never a write to the default branch, never a merge."""

import base64
import json
from typing import Any

import httpx2
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from kyro_api.improve.github import GitHubApp, GitHubError, valid_path, valid_repository

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PEM = KEY.private_bytes(
    serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
).decode()
PAGE = "<h1>Fees</h1>\n<p>Our fees are fair.</p>\n"


class FakeGitHub:
    def __init__(self, default: str = "main", text: str = PAGE, branch_exists: bool = False):
        self.default = default
        self.files = {default: text}
        self.branch_exists = branch_exists
        self.pulls: list[dict[str, Any]] = []
        self.calls: list[tuple[str, str, Any]] = []
        self.revoked: list[str] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        form = request.headers.get("content-type", "").startswith("application/x-www")
        body = json.loads(request.content) if request.content and not form else None
        path = request.url.path
        self.calls.append((request.method, path, body))
        token = request.headers.get("authorization", "").removeprefix("Bearer ")
        if path.startswith("/app/"):
            claims = jwt.decode(token, KEY.public_key(), algorithms=["RS256"])
            assert claims["iss"] == "123"
        if path == "/login/oauth/access_token":
            good = b"code=good" in request.content
            return httpx2.Response(200, json={"access_token": "ghu_user"} if good else {})
        if path == "/user/installations":
            assert token == "ghu_user"  # noqa: S105  (the fake's own token)
            return httpx2.Response(200, json={"installations": [{"id": 7}]})
        if path == "/user/installations/7/repositories":
            return httpx2.Response(200, json={"repositories": [
                {"full_name": "zafar/site", "permissions": {"push": True}},
                {"full_name": "zafar/billing", "permissions": {"push": False, "pull": True}},
            ]})  # fmt: skip
        if path == "/applications/Iv1.test/token" and request.method == "DELETE":
            self.revoked.append(body["access_token"])
            return httpx2.Response(204)
        if path == "/app/installations/7":
            return httpx2.Response(200, json={"id": 7, "account": {"login": "zafar"}})
        if path == "/app/installations/7/access_tokens":
            return httpx2.Response(201, json={"token": "ghs_test"})
        assert token == "ghs_test"  # noqa: S105  (the fake's own token)
        if path == "/installation/repositories":
            return httpx2.Response(200, json={"repositories": [{"full_name": "zafar/site"}]})
        if path == "/repos/zafar/site":
            return httpx2.Response(200, json={"default_branch": self.default})
        if path == f"/repos/zafar/site/git/ref/heads/{self.default}":
            return httpx2.Response(200, json={"object": {"sha": "abc123"}})
        if path.startswith("/repos/zafar/site/compare/"):
            branch = path.split("...", 1)[1]
            ahead = int(
                self.files.get(branch, self.files[self.default]) != self.files[self.default]
            )
            return httpx2.Response(200, json={"ahead_by": ahead})
        if path.startswith("/repos/zafar/site/git/ref/heads/kyro/"):
            return httpx2.Response(200 if self.branch_exists else 404, json={})
        if path == "/repos/zafar/site/git/refs":
            if self.branch_exists:
                return httpx2.Response(422, json={"message": "Reference already exists"})
            self.files[body["ref"].removeprefix("refs/heads/")] = self.files[self.default]
            self.branch_exists = True
            return httpx2.Response(201, json={})
        if path == "/repos/zafar/site/contents/pages/fees.html":
            branch = request.url.params.get("ref") or (body or {}).get("branch")
            if request.method == "GET":
                text = self.files.get(branch, self.files[self.default])
                return httpx2.Response(200, json={
                    "type": "file", "encoding": "base64", "size": len(text), "sha": "f1",
                    "content": base64.b64encode(text.encode()).decode()})  # fmt: skip
            self.files[branch] = base64.b64decode(body["content"]).decode()
            return httpx2.Response(200, json={})
        if path == "/repos/zafar/site/pulls" and request.method == "GET":
            return httpx2.Response(200, json=self.pulls)
        if path == "/repos/zafar/site/pulls":
            pull = {"html_url": "https://github.com/zafar/site/pull/5", "number": 5}
            self.pulls.append(pull)
            return httpx2.Response(201, json=pull)
        return httpx2.Response(404, json={})


def app(fake: FakeGitHub) -> GitHubApp:
    return GitHubApp("123", PEM, "kyro-test", "Iv1.test", "test-secret",
                     transport=httpx2.MockTransport(fake))  # fmt: skip


EDITS = [("Our fees are fair.", "A return costs Rs 5,000.")]


def opened(fake: FakeGitHub) -> Any:
    return app(fake).open_pull_request(
        7, "zafar/site", "pages/fees.html", EDITS, change_id="0a1b2c3d", title="Kyro: fees",
        body="Review before merging.",
    )  # fmt: skip


def test_a_pull_request_from_a_kyro_branch_and_nothing_on_the_default_branch() -> None:
    fake = FakeGitHub()
    pull = opened(fake)
    assert (pull.branch, pull.base, pull.created) == ("kyro/change-0a1b2c3d", "main", True)
    assert fake.files["main"] == PAGE  # The default branch is untouched.
    assert "A return costs Rs 5,000." in fake.files["kyro/change-0a1b2c3d"]
    writes = [c for c in fake.calls if c[0] in ("POST", "PUT", "PATCH", "DELETE")]
    assert all("merge" not in path for _, path, _ in fake.calls)
    assert [b.get("branch") for m, _, b in writes if m == "PUT"] == ["kyro/change-0a1b2c3d"]
    pr = next(b for m, p, b in writes if p.endswith("/pulls"))
    assert (pr["head"], pr["base"]) == ("kyro/change-0a1b2c3d", "main")
    token = next(b for m, p, b in writes if p.endswith("/access_tokens"))
    assert token == {"permissions": {"contents": "write", "pull_requests": "write"},
                     "repositories": ["site"]}  # fmt: skip


def test_a_retry_finds_the_same_branch_and_pull_request() -> None:
    fake = FakeGitHub()
    first = opened(fake)
    again = opened(fake)
    assert again.url == first.url and not again.created
    assert len(fake.pulls) == 1
    assert sum(1 for m, _, _ in fake.calls if m == "PUT") == 1


def test_a_default_branch_named_like_ours_is_never_written() -> None:
    fake = FakeGitHub(default="kyro/change-0a1b2c3d")
    with pytest.raises(GitHubError) as error:
        opened(fake)
    assert error.value.code == "github_default_branch"
    assert not [c for c in fake.calls if c[0] in ("PUT", "POST") and "access_tokens" not in c[1]]


def test_text_not_in_the_file_is_refused() -> None:
    fake = FakeGitHub(text="<p>Something else.</p>")
    with pytest.raises(GitHubError) as error:
        opened(fake)
    assert error.value.code == "github_text_not_found"
    assert not [c for c in fake.calls if c[0] == "PUT"] and not fake.pulls


def test_merge_and_delete_are_never_sent() -> None:
    client = app(FakeGitHub())
    for method, path in [("PUT", "/repos/zafar/site/pulls/5/merge"), ("DELETE", "/repos/x/y")]:
        with pytest.raises(GitHubError):
            client._send(method, path, "ghs_test")


@pytest.mark.parametrize("path", ["../etc/passwd", "/abs.html", "a/../b", "a//b", "a\\b", ""])
def test_unsafe_paths_are_refused(path: str) -> None:
    assert not valid_path(path)


def test_names() -> None:
    assert valid_repository("zafar/site") and valid_path("pages/fees.html")
    assert not valid_repository("zafar/site/extra") and not valid_repository("../x")
    assert "kyro-test" in app(FakeGitHub()).install_url("s") and "PRIVATE" not in repr(
        app(FakeGitHub())
    )


def test_the_installation() -> None:
    assert app(FakeGitHub()).installation(7)["id"] == 7


def test_only_repositories_the_user_can_push_to_and_the_token_is_revoked() -> None:
    fake = FakeGitHub()
    client = app(fake)
    assert client.user_repositories("good", 7) == ["zafar/site"]  # Not zafar/billing.
    assert fake.revoked == ["ghu_user"]
    with pytest.raises(GitHubError) as error:
        client.user_repositories("good", 8)  # Not an installation of theirs.
    assert error.value.code == "github_not_yours" and fake.revoked == ["ghu_user"] * 2
    with pytest.raises(GitHubError):
        client.user_repositories("stolen", 7)


def test_a_file_named_merge_is_not_refused_but_merging_is() -> None:
    client = app(FakeGitHub())
    with pytest.raises(GitHubError):
        client._send("PUT", "/repos/zafar/site/pulls/5/merge", "ghs_test")
    assert client._send("GET", "/repos/zafar/site/contents/docs/merge.md", "ghs_test")


def test_a_deletion_is_written_even_though_its_empty_final_is_in_the_file() -> None:
    fake = FakeGitHub()
    app(fake).open_pull_request(
        7, "zafar/site", "pages/fees.html", [("Our fees are fair.", "")], change_id="0a1b2c3d",
        title="t", body="b",
    )  # fmt: skip
    assert "Our fees are fair." not in fake.files["kyro/change-0a1b2c3d"]


def test_a_retry_never_applies_an_edit_twice() -> None:  # Review: original inside its final
    fake = FakeGitHub(text="<p>Lahore</p>\n")
    client = app(fake)
    edits = [("Lahore", "Lahore, Pakistan")]
    for _ in range(2):
        client.open_pull_request(7, "zafar/site", "pages/fees.html", edits,
                                 change_id="0a1b2c3d", title="t", body="b")  # fmt: skip
    assert fake.files["kyro/change-0a1b2c3d"] == "<p>Lahore, Pakistan</p>\n"
