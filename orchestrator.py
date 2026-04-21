"""Orchestrator: pulls issues, decomposes tasks, assigns to workers, reviews results."""
import logging
import re

from tasks import TaskBoard, SubTask, TaskStatus
from github_tasks import GitHubTasks
from worker import Worker

log = logging.getLogger("orchestrator")


class Orchestrator:
    def __init__(self, config: dict):
        self.config = config
        self.board = TaskBoard(config.get("tasks_file", ".tasks.json"))
        self.gh = GitHubTasks(config["repo"])
        self.workers = {
            wid: Worker(wid, config.get("workspace", "./workspace"))
            for wid in config["workers"]
        }
        self._seen_issues: set[int] = {
            t.issue_number for t in self.board.tasks.values()
        }

    def poll_issues(self):
        """Fetch new issues from GitHub and add as tasks."""
        label = self.config.get("task_label", "agent-task")
        issues = self.gh.fetch_open_issues(label)
        new = 0
        for issue in issues:
            if issue["number"] in self._seen_issues:
                continue
            for task in self._decompose(issue):
                self.board.add_task(task)
                new += 1
            self._seen_issues.add(issue["number"])
            self.gh.comment_issue(issue["number"], f"🤖 Picked up. Decomposed into subtasks.")
        if new:
            log.info("Added %d new tasks from %d issues", new, len(issues))

    def _decompose(self, issue: dict) -> list[SubTask]:
        """Split issue into subtasks. Use ## subtask headers in body, or 1 task per issue."""
        body = issue.get("body", "") or ""
        sections = re.split(r"^## subtask\s*", body, flags=re.MULTILINE | re.IGNORECASE)

        if len(sections) <= 1:
            return [SubTask(
                title=issue["title"],
                description=body,
                issue_number=issue["number"],
            )]

        tasks = []
        for section in sections[1:]:
            lines = section.strip().splitlines()
            title = lines[0].strip() if lines else issue["title"]
            desc = "\n".join(lines[1:]).strip() if len(lines) > 1 else ""
            tasks.append(SubTask(
                title=title,
                description=desc,
                issue_number=issue["number"],
            ))
        return tasks

    def get_idle_workers(self) -> list[str]:
        busy = {t.assigned_to for t in self.board.tasks.values()
                if t.status in (TaskStatus.ASSIGNED, TaskStatus.IN_PROGRESS)}
        return [wid for wid in self.workers if wid not in busy]

    def assign_tasks(self):
        """Assign pending tasks to idle workers."""
        pending = self.board.get_pending()
        idle = self.get_idle_workers()
        for task, wid in zip(pending, idle):
            branch = f"task/{task.id}"
            self.board.assign(task.id, wid, branch)
            log.info("Assigned [%s] to %s on branch %s", task.title, wid, branch)

            # Execute immediately
            self.board.update_status(task.id, TaskStatus.IN_PROGRESS)
            result = self.workers[wid].execute(task)

            if result["success"]:
                self.board.update_status(task.id, TaskStatus.REVIEW, result["message"])
            else:
                self.board.update_status(task.id, TaskStatus.FAILED, result["message"])
                self.gh.comment_issue(task.issue_number, f"❌ Task `{task.title}` failed: {result['message']}")

    def check_results(self):
        """Review completed tasks: run tests, create PR, close issue."""
        for task in self.board.get_in_review():
            log.info("Reviewing [%s]", task.title)
            worker = self.workers.get(task.assigned_to)
            if not worker:
                continue

            test_result = worker.run_tests(task)
            if test_result["success"]:
                try:
                    pr = self.gh.create_pr(
                        title=f"feat: {task.title}",
                        body=f"Closes #{task.issue_number}\n\n{task.description}",
                        head=task.branch,
                    )
                    self.gh.comment_issue(task.issue_number, f"✅ PR #{pr} created.")
                    self.board.update_status(task.id, TaskStatus.DONE, f"PR #{pr}")
                    if self.config.get("auto_close_issues", True):
                        self.gh.close_issue(task.issue_number)
                except Exception as e:
                    log.warning("PR creation failed for [%s]: %s", task.title, e)
                    self.board.update_status(task.id, TaskStatus.DONE, f"pushed, PR failed: {e}")
            else:
                self.board.update_status(task.id, TaskStatus.FAILED, test_result["output"][:500])
                self.gh.comment_issue(task.issue_number, f"❌ Tests failed for `{task.title}`")

    def run_cycle(self):
        """One complete scheduling cycle."""
        log.info("--- Cycle start ---")
        self.poll_issues()
        self.assign_tasks()
        self.check_results()
        log.info(self.board.summary())
        log.info("--- Cycle end ---")
