"""GitHub Issues integration via gh CLI."""
import json
import subprocess


class GitHubTasks:
    def __init__(self, repo: str):
        self.repo = repo

    def _gh(self, args: list[str], check=True) -> str:
        r = subprocess.run(
            ["gh"] + args + ["-R", self.repo],
            capture_output=True, text=True, timeout=30,
        )
        if check and r.returncode != 0:
            raise RuntimeError(f"gh {' '.join(args)} failed: {r.stderr.strip()}")
        return r.stdout.strip()

    def _git(self, args: list[str], cwd: str = ".") -> str:
        r = subprocess.run(
            ["git"] + args, capture_output=True, text=True, cwd=cwd, timeout=60,
        )
        if r.returncode != 0:
            raise RuntimeError(f"git {' '.join(args)} failed: {r.stderr.strip()}")
        return r.stdout.strip()

    def fetch_open_issues(self, label: str = "agent-task") -> list[dict]:
        out = self._gh(["issue", "list", "--label", label, "--state", "open", "--json", "number,title,body,labels"])
        return json.loads(out) if out else []

    def create_issue(self, title: str, body: str, labels: list[str] = None) -> int:
        args = ["issue", "create", "--title", title, "--body", body]
        if labels:
            for l in labels:
                args.extend(["--label", l])
        out = self._gh(args)
        # gh returns URL like https://github.com/user/repo/issues/1
        return int(out.rstrip("/").split("/")[-1])

    def comment_issue(self, number: int, body: str):
        self._gh(["issue", "comment", str(number), "--body", body])

    def close_issue(self, number: int):
        self._gh(["issue", "close", str(number)])

    def add_label(self, number: int, label: str):
        self._gh(["issue", "edit", str(number), "--add-label", label])

    def create_branch(self, name: str, cwd: str = "."):
        self._git(["checkout", "-b", name], cwd)

    def push_branch(self, branch: str, cwd: str = "."):
        self._git(["push", "-u", "origin", branch], cwd)

    def create_pr(self, title: str, body: str, head: str, base: str = "main") -> int:
        out = self._gh(["pr", "create", "--title", title, "--body", body, "--head", head, "--base", base])
        return int(out.rstrip("/").split("/")[-1])
