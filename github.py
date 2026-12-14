import os

import httpx
from dotenv import load_dotenv

from repo import git

load_dotenv()

API = "https://api.github.com"


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}


def _creds(repo: str | None, token: str | None) -> tuple[str, str]:
    return repo or os.environ["GITHUB_REPO"], token or os.environ["GITHUB_TOKEN"]


def create_repo(name: str) -> str:
    """Create a private repo on your account and return 'owner/name'."""
    token = os.environ["GITHUB_ADMIN_TOKEN"]
    r = httpx.post(
        f"{API}/user/repos",
        headers=_headers(token),
        json={"name": name, "private": True},
        timeout=30,
    )
    if r.status_code != 201:
        raise RuntimeError(f"create repo failed: {r.status_code} {r.json().get('message')}")
    return r.json()["full_name"]


def push_branch(branch: str, repo: str | None = None, token: str | None = None, include_main: bool = False) -> None:
    """Push the branch (and optionally main) using the token."""
    repo, token = _creds(repo, token)
    url = f"https://x-access-token:{token}@github.com/{repo}.git"
    refs = [f"{branch}:{branch}"] + (["main:main"] if include_main else [])
    try:
        git("-c","credential.helper=",push, url, *refs)
    except RuntimeError as e:
        raise RuntimeError(str(e).replace(token, "***")) from None


def open_pr(branch: str, title: str, body: str, repo: str | None = None, token: str | None = None) -> str:
    """Open a pull request from `branch` into main and return its web URL."""
    repo, token = _creds(repo, token)
    r = httpx.post(
        f"{API}/repos/{repo}/pulls",
        headers=_headers(token),
        json={"title": title, "head": branch, "base": "main", "body": body},
        timeout=30,
    )
    if r.status_code != 201:
        raise RuntimeError(f"PR failed: {r.status_code} {r.json().get('message')}")
    return r.json()["html_url"]