"""Sub-agent worker: receives tasks, executes dev work, commits and reports."""
import logging
import subprocess
from pathlib import Path

from tasks import SubTask, TaskStatus

log = logging.getLogger("worker")


class Worker:
    def __init__(self, worker_id: str, workspace: str):
        self.id = worker_id
        self.workspace = Path(workspace)
        self.workspace.mkdir(parents=True, exist_ok=True)

    def _shell(self, cmd: str, cwd: str = None) -> tuple[int, str]:
        r = subprocess.run(
            cmd, shell=True, capture_output=True, text=True,
            cwd=cwd or str(self.workspace), timeout=300,
        )
        return r.returncode, (r.stdout + r.stderr).strip()

    def _git(self, args: str, cwd: str = None) -> str:
        code, out = self._shell(f"git {args}", cwd)
        if code != 0:
            raise RuntimeError(f"git {args}: {out}")
        return out

    def execute(self, task: SubTask) -> dict:
        """Execute a development task. Returns {success, message, files_changed}."""
        log.info("[%s] Starting task: %s", self.id, task.title)
        try:
            # Ensure we're on main and up to date
            self._git("checkout main")
            self._git("pull --rebase origin main")

            # Create feature branch
            branch = task.branch or f"task/{task.id}"
            self._git(f"checkout -b {branch}")

            # --- Dev work (placeholder: create task file) ---
            # In production, replace this with AI-driven code generation
            task_file = self.workspace / f"task_{task.id}.py"
            task_file.write_text(
                f'"""Task: {task.title}\n\n{task.description}\n"""\n'
                f"# TODO: implement\n"
            )

            # Commit and push
            self._git("add -A")
            self._git(f'commit -m "feat: {task.title} [#{task.issue_number}]"')
            self._git(f"push -u origin {branch}")

            files = self._git("diff --name-only HEAD~1").split("\n")
            log.info("[%s] Task done: %s", self.id, task.title)
            return {"success": True, "message": "completed", "files_changed": files}

        except Exception as e:
            log.error("[%s] Task failed: %s - %s", self.id, task.title, e)
            return {"success": False, "message": str(e), "files_changed": []}

    def run_tests(self, task: SubTask) -> dict:
        """Run tests in the workspace."""
        code, out = self._shell("python -m pytest tests/ -v --tb=short")
        return {"success": code == 0, "output": out}
