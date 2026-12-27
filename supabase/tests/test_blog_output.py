"""Article output on a real database: Copy, Download and the article pull request (FR-5.4, BR-14,
BR-19, FT-19, FT-67). GitHub is a recorded fake; nothing is called. Kyro never publishes and
never merges."""

import base64
import re
from typing import Any

import httpx2
import psycopg
from fastapi.testclient import TestClient
from test_blog_drafts import generated
from test_blog_generation import forget_calls, settings  # noqa: F401 - fixtures
from test_brands_api import code
from test_credits import left
from test_github_api import connect, with_github
from tests.test_github import FakeGitHub  # type: ignore[import-not-found]

Connection = psycopg.Connection[Any]


class ArticleGitHub(FakeGitHub):  # type: ignore[misc]
    """The fake, with new files: a path that does not exist answers 404 until it is written."""

    def __init__(self, existing: dict[str, str] | None = None) -> None:
        super().__init__()
        self.new: dict[tuple[str, str], str] = {
            (self.default, path): text for path, text in (existing or {}).items()
        }

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        path = request.url.path
        prefix = "/repos/zafar/site/contents/"
        if path.startswith(prefix) and not path.endswith("pages/fees.html"):
            self.calls.append((request.method, path, None))
            name = path.removeprefix(prefix)
            if request.method == "GET":
                branch = request.url.params.get("ref")
                text = self.new.get((branch, name), self.new.get((self.default, name)))
                if text is None:
                    return httpx2.Response(404, json={"message": "Not Found"})
                return httpx2.Response(200, json={"type": "file", "sha": "f2"})
            body = __import__("json").loads(request.content)
            assert "sha" not in body  # Created, never overwritten.
            self.new[(body["branch"], name)] = base64.b64decode(body["content"]).decode()
            return httpx2.Response(201, json={})
        if path.startswith("/repos/zafar/site/compare/"):
            branch = path.split("...", 1)[1]
            ahead = any(b == branch for b, _ in self.new)
            self.calls.append((request.method, path, None))
            return httpx2.Response(200, json={"ahead_by": int(ahead)})
        return super().__call__(request)  # type: ignore[no-any-return]


def on_pro(db: Connection, user: Any) -> None:
    db.execute("update subscriptions set plan_id = 'pro' where user_id = %s", (user,))


def test_copy_and_downloads_record_the_export(api: TestClient, db: Connection) -> None:
    """Every format works; the first export is recorded, and then discarding refunds nothing."""
    path, headers, _, user, draft = generated(api, db)
    copied = api.post(f"{path}/blog/drafts/{draft}/copy", headers=headers)
    assert copied.status_code == 200, copied.text
    found = copied.json()
    assert found["markdown"].startswith("---\nMeta title:")
    assert found["html"].startswith("<!DOCTYPE html>") and "new page" in found["hint"]
    media = {"md": "text/markdown", "html": "text/html", "txt": "text/plain",
             "docx": "application/vnd.openxmlformats"}  # fmt: skip
    for kind, prefix in media.items():
        got = api.get(f"{path}/blog/drafts/{draft}/export?format={kind}", headers=headers)
        assert got.status_code == 200 and got.headers["content-type"].startswith(prefix)
        assert got.headers["content-disposition"].endswith(f'.{kind}"')
    row = db.execute("select export_kind, exported_at from article_drafts where id = %s",
                     (draft,)).fetchone()  # fmt: skip
    assert row is not None and row[0] == "copy" and row[1] is not None
    before = left(db, user)
    assert api.post(f"{path}/blog/drafts/{draft}/discard", headers=headers).json()["refunded"] == 0
    assert left(db, user) == before


def test_the_pull_request_is_paid_and_needs_github(api: TestClient, db: Connection) -> None:
    path, headers, _, user, draft = generated(api, db)
    url = f"{path}/blog/drafts/{draft}/pull-request"
    assert code(api.post(url, json={}, headers=headers)) == (503, "github_unavailable")
    with_github(api, ArticleGitHub())
    assert code(api.post(url, json={}, headers=headers)) == (409, "github_not_connected")
    db.execute("update subscriptions set status = 'ended' where user_id = %s", (user,))
    refused = api.post(url, json={}, headers=headers)
    assert code(refused) == (402, "plan_required")
    assert refused.json()["detail"]["required_plan"] == "starter"


def test_the_pull_request_adds_only_the_article(api: TestClient, db: Connection) -> None:
    """FT-67: one new file on a Kyro-named branch; the default branch is untouched; no merge."""
    fake = ArticleGitHub()
    with_github(api, fake)
    path, headers, _, user, draft = generated(api, db)
    on_pro(db, user)
    assert connect(api, path, headers).status_code == 200
    api.put(f"{path}/github", json={"repository": "zafar/site"}, headers=headers)
    url = f"{path}/blog/drafts/{draft}/pull-request"
    assert api.post(url, json={"path": "../etc/x.md"}, headers=headers).status_code == 422
    assert api.post(url, json={"path": "pages/x.html"}, headers=headers).status_code == 422
    pull = api.post(url, json={}, headers=headers)
    assert pull.status_code == 200, pull.text
    branch = pull.json()["branch"]
    assert re.fullmatch(r"kyro/article-[0-9a-f]{16}", branch) and pull.json()["base"] == "main"
    assert list(fake.new) == [(branch, "content/blog/annual-return-fees.md")]
    assert fake.new[(branch, "content/blog/annual-return-fees.md")].startswith("---\n")
    writes = [p for method, p, _ in fake.calls if method in ("PUT", "POST")]
    assert all("merge" not in p for p in writes)
    again = api.post(url, json={}, headers=headers)  # The same branch and pull request.
    assert again.json()["url"] == pull.json()["url"] and len(fake.new) == 1
    row = db.execute("select export_kind, export_ref from article_drafts where id = %s",
                     (draft,)).fetchone()  # fmt: skip
    assert row == ("pull_request", pull.json()["url"])


def test_an_existing_file_is_never_overwritten(api: TestClient, db: Connection) -> None:
    fake = ArticleGitHub(existing={"content/blog/annual-return-fees.md": "Theirs."})
    with_github(api, fake)
    path, headers, _, user, draft = generated(api, db)
    on_pro(db, user)
    connect(api, path, headers)
    api.put(f"{path}/github", json={"repository": "zafar/site"}, headers=headers)
    found = api.post(f"{path}/blog/drafts/{draft}/pull-request", json={}, headers=headers)
    assert code(found) == (409, "github_file_exists")
    assert fake.new == {("main", "content/blog/annual-return-fees.md"): "Theirs."}


def test_free_cannot_export(api: TestClient, db: Connection) -> None:
    path, headers, _, user, draft = generated(api, db)
    db.execute("delete from subscriptions where user_id = %s", (user,))
    assert code(api.post(f"{path}/blog/drafts/{draft}/copy", headers=headers))[0] == 402
    got = api.get(f"{path}/blog/drafts/{draft}/export?format=md", headers=headers)
    assert got.status_code == 402


def test_a_discarded_draft_is_never_exported(api: TestClient, db: Connection) -> None:
    path, headers, _, _, draft = generated(api, db)
    api.post(f"{path}/blog/drafts/{draft}/discard", headers=headers)
    assert code(api.post(f"{path}/blog/drafts/{draft}/copy", headers=headers)) == (
        404, "draft_not_found",
    )  # fmt: skip
    got = api.get(f"{path}/blog/drafts/{draft}/export?format=md", headers=headers)
    assert got.status_code == 404
