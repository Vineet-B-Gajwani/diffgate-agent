import os

import httpx
from dotenv import load_dotenv

from repo import git

load_dotenv()

API = "https://api.github.com"


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
        "Accept": "application/vnd.github+json",
    }


def push_branch(branch: str) -> None:
    """Push the branch to the GitHub repo named in GITHUB_REPO, using the token."""
    repo = os.environ["GITHUB_REPO"]
    token = os.environ["GITHUB_TOKEN"]
    url = f"https://x-access-token:{token}@github.com/{repo}.git"
    try:
        git("push", url, f"{branch}:{branch}")
    except RuntimeError as e:
        # git's error text can contain the URL, so strip the token before re-raising
        raise RuntimeError(str(e).replace(token, "***")) from None


def open_pr(branch: str, title: str, body: str) -> str:
    """Open a pull request from `branch` into main and return its web URL."""
    repo = os.environ["GITHUB_REPO"]
    r = httpx.post(
        f"{API}/repos/{repo}/pulls",
        headers=_headers(),
        json={"title": title, "head": branch, "base": "main", "body": body},
        timeout=30,
    )
    if r.status_code != 201:
        raise RuntimeError(f"PR failed: {r.status_code} {r.json().get('message')}")
    return r.json()["html_url"]