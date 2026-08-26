"""GitHub API analyzer."""

import httpx
from rich.console import Console

console = Console()


class GitHubAnalyzer:
    """Analyze GitHub PRs."""

    def __init__(self, token: str | None = None):
        self.token = token
        self.base_url = "https://api.github.com"
        self.headers = {
            "Accept": "application/vnd.github.v3+json",
        }
        if token:
            self.headers["Authorization"] = f"token {token}"

    def fetch_pr(self, owner: str, repo: str, pull_number: int) -> dict:
        """Fetch PR data from GitHub."""
        with httpx.Client() as client:
            # Get PR details
            pr_response = client.get(
                f"{self.base_url}/repos/{owner}/{repo}/pulls/{pull_number}",
                headers=self.headers,
            )
            pr_response.raise_for_status()
            pr_data = pr_response.json()

            # Get PR files
            files_response = client.get(
                f"{self.base_url}/repos/{owner}/{repo}/pulls/{pull_number}/files",
                headers=self.headers,
            )
            files_response.raise_for_status()
            files = files_response.json()

            return {
                "title": pr_data["title"],
                "body": pr_data.get("body", ""),
                "author": pr_data["user"]["login"],
                "state": pr_data["state"],
                "files": [
                    {
                        "filename": f["filename"],
                        "status": f["status"],
                        "additions": f["additions"],
                        "deletions": f["deletions"],
                        "patch": f.get("patch", ""),
                    }
                    for f in files
                ],
            }

    def get_file_commits(
        self, owner: str, repo: str, filename: str, limit: int = 100
    ) -> list[dict]:
        """Get commit history for a file."""
        with httpx.Client() as client:
            response = client.get(
                f"{self.base_url}/repos/{owner}/{repo}/commits",
                headers=self.headers,
                params={"path": filename, "per_page": limit},
            )
            response.raise_for_status()
            commits = response.json()

            return [
                {
                    "sha": c["sha"],
                    "message": c["commit"]["message"],
                    "author": c["commit"]["author"]["name"],
                    "date": c["commit"]["author"]["date"],
                }
                for c in commits
            ]
