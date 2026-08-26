"""Historical patterns analyzer."""

from datetime import datetime, timedelta

import httpx


class HistoricalAnalyzer:
    """Analyze historical patterns of PR files."""

    def __init__(self, token: str | None = None):
        self.token = token
        self.base_url = "https://api.github.com"
        self.headers = {
            "Accept": "application/vnd.github.v3+json",
        }
        if token:
            self.headers["Authorization"] = f"token {token}"

    def analyze(self, owner: str, repo: str, files: list[dict]) -> dict:
        """Analyze historical patterns of PR files."""
        total_change_frequency = 0
        most_recent_date = datetime.min
        total_past_bugs = 0
        contributor_stats: dict[str, int] = {}

        for file in files:
            filename = file.get("filename")
            if not filename:
                continue

            try:
                commits = self._get_file_commits(owner, repo, filename)

                # Count changes in last 30 days
                thirty_days_ago = datetime.now() - timedelta(days=30)
                recent_commits = [
                    c for c in commits
                    if datetime.fromisoformat(
                        c["date"].replace("Z", "+00:00")
                    ).replace(tzinfo=None) > thirty_days_ago
                ]
                total_change_frequency += len(recent_commits)

                # Find most recent change
                if commits:
                    latest_date = datetime.fromisoformat(
                        commits[0]["date"].replace("Z", "+00:00")
                    ).replace(tzinfo=None)
                    if latest_date > most_recent_date:
                        most_recent_date = latest_date

                # Count contributors
                for commit in commits:
                    author = commit["author"]
                    contributor_stats[author] = contributor_stats.get(author, 0) + 1

                # Check for bug-fix related commits
                bug_fix_commits = [
                    c for c in commits
                    if any(
                        word in c["message"].lower()
                        for word in ["fix", "bug", "patch", "hotfix"]
                    )
                ]
                total_past_bugs += len(bug_fix_commits)

            except Exception:
                # Skip files that can't be accessed
                continue

        # Get top contributors
        sorted_contributors = sorted(
            contributor_stats.items(), key=lambda x: x[1], reverse=True
        )[:5]
        main_contributors = [name for name, _ in sorted_contributors]

        # Calculate average change frequency
        avg_change_frequency = (
            round(total_change_frequency / max(len(files), 1))
        )

        return {
            "change_frequency": avg_change_frequency,
            "last_changed": self._format_date(most_recent_date),
            "past_bugs": total_past_bugs,
            "main_contributors": main_contributors,
        }

    def _get_file_commits(self, owner: str, repo: str, filename: str) -> list[dict]:
        """Get commit history for a file."""
        with httpx.Client() as client:
            response = client.get(
                f"{self.base_url}/repos/{owner}/{repo}/commits",
                headers=self.headers,
                params={"path": filename, "per_page": 100},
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

    def _format_date(self, date: datetime) -> str:
        """Format date to human readable string."""
        if date == datetime.min:
            return "Never"

        now = datetime.now()
        diff = now - date
        days = diff.days

        if days == 0:
            return "Today"
        elif days == 1:
            return "Yesterday"
        elif days < 7:
            return f"{days} days ago"
        elif days < 30:
            return f"{days // 7} weeks ago"
        elif days < 365:
            return f"{days // 30} months ago"
        else:
            return f"{days // 365} years ago"
