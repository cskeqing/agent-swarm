"""Task model and state management."""
import json
import time
import uuid
from dataclasses import dataclass, field, asdict
from enum import Enum
from pathlib import Path


class TaskStatus(str, Enum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    REVIEW = "review"
    DONE = "done"
    FAILED = "failed"


@dataclass
class SubTask:
    title: str
    description: str
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    status: TaskStatus = TaskStatus.PENDING
    assigned_to: str = ""
    branch: str = ""
    issue_number: int = 0
    result: str = ""
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)


class TaskBoard:
    def __init__(self, path: str = ".tasks.json"):
        self.path = Path(path)
        self.tasks: dict[str, SubTask] = {}
        self._load()

    def _load(self):
        if self.path.exists():
            for tid, d in json.loads(self.path.read_text()).items():
                d["status"] = TaskStatus(d["status"])
                self.tasks[tid] = SubTask(**d)

    def _save(self):
        data = {tid: asdict(t) for tid, t in self.tasks.items()}
        for d in data.values():
            d["status"] = d["status"].value if isinstance(d["status"], TaskStatus) else d["status"]
        self.path.write_text(json.dumps(data, indent=2))

    def add_task(self, task: SubTask):
        self.tasks[task.id] = task
        self._save()

    def get_pending(self) -> list[SubTask]:
        return [t for t in self.tasks.values() if t.status == TaskStatus.PENDING]

    def get_by_worker(self, worker_id: str) -> list[SubTask]:
        return [t for t in self.tasks.values() if t.assigned_to == worker_id and t.status in (TaskStatus.ASSIGNED, TaskStatus.IN_PROGRESS)]

    def get_in_review(self) -> list[SubTask]:
        return [t for t in self.tasks.values() if t.status == TaskStatus.REVIEW]

    def update_status(self, task_id: str, status: TaskStatus, result: str = ""):
        if task_id in self.tasks:
            self.tasks[task_id].status = status
            self.tasks[task_id].updated_at = time.time()
            if result:
                self.tasks[task_id].result = result
            self._save()

    def assign(self, task_id: str, worker_id: str, branch: str):
        t = self.tasks[task_id]
        t.assigned_to = worker_id
        t.branch = branch
        t.status = TaskStatus.ASSIGNED
        t.updated_at = time.time()
        self._save()

    def summary(self) -> str:
        counts = {}
        for t in self.tasks.values():
            counts[t.status.value] = counts.get(t.status.value, 0) + 1
        lines = [f"TaskBoard: {len(self.tasks)} tasks"]
        for s, c in sorted(counts.items()):
            lines.append(f"  {s}: {c}")
        return "\n".join(lines)
