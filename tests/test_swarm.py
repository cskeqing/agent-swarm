"""Tests for agent-swarm core modules."""
import json
import sys
import os
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from tasks import TaskBoard, SubTask, TaskStatus
from orchestrator import Orchestrator


# --- TaskBoard ---

class TestTaskBoard:
    def test_add_and_get_pending(self, tmp_path):
        board = TaskBoard(str(tmp_path / "t.json"))
        t = SubTask(title="test", description="desc")
        board.add_task(t)
        assert len(board.get_pending()) == 1

    def test_assign(self, tmp_path):
        board = TaskBoard(str(tmp_path / "t.json"))
        t = SubTask(title="test", description="desc")
        board.add_task(t)
        board.assign(t.id, "worker-1", "task/abc")
        assert board.tasks[t.id].status == TaskStatus.ASSIGNED
        assert board.tasks[t.id].assigned_to == "worker-1"
        assert len(board.get_pending()) == 0

    def test_update_status(self, tmp_path):
        board = TaskBoard(str(tmp_path / "t.json"))
        t = SubTask(title="test", description="desc")
        board.add_task(t)
        board.update_status(t.id, TaskStatus.DONE, "ok")
        assert board.tasks[t.id].status == TaskStatus.DONE
        assert board.tasks[t.id].result == "ok"

    def test_persistence(self, tmp_path):
        path = str(tmp_path / "t.json")
        board = TaskBoard(path)
        t = SubTask(title="persist", description="test")
        board.add_task(t)
        # Reload
        board2 = TaskBoard(path)
        assert t.id in board2.tasks
        assert board2.tasks[t.id].title == "persist"

    def test_summary(self, tmp_path):
        board = TaskBoard(str(tmp_path / "t.json"))
        board.add_task(SubTask(title="a", description=""))
        board.add_task(SubTask(title="b", description=""))
        s = board.summary()
        assert "2 tasks" in s
        assert "pending" in s

    def test_get_by_worker(self, tmp_path):
        board = TaskBoard(str(tmp_path / "t.json"))
        t = SubTask(title="test", description="")
        board.add_task(t)
        board.assign(t.id, "w1", "b")
        assert len(board.get_by_worker("w1")) == 1
        assert len(board.get_by_worker("w2")) == 0

    def test_get_in_review(self, tmp_path):
        board = TaskBoard(str(tmp_path / "t.json"))
        t = SubTask(title="test", description="")
        board.add_task(t)
        board.update_status(t.id, TaskStatus.REVIEW)
        assert len(board.get_in_review()) == 1


# --- SubTask ---

class TestSubTask:
    def test_defaults(self):
        t = SubTask(title="t", description="d")
        assert t.status == TaskStatus.PENDING
        assert t.assigned_to == ""
        assert len(t.id) == 8

    def test_unique_ids(self):
        ids = {SubTask(title="t", description="d").id for _ in range(100)}
        assert len(ids) == 100


# --- Orchestrator decompose ---

class TestDecompose:
    def _make_orch(self, tmp_path):
        config = {
            "repo": "test/repo",
            "workspace": str(tmp_path / "ws"),
            "workers": ["w1", "w2", "w3"],
            "tasks_file": str(tmp_path / "t.json"),
        }
        with patch("orchestrator.GitHubTasks"), patch("orchestrator.Worker"):
            return Orchestrator(config)

    def test_single_task(self, tmp_path):
        orch = self._make_orch(tmp_path)
        issue = {"number": 1, "title": "Do something", "body": "Details here"}
        tasks = orch._decompose(issue)
        assert len(tasks) == 1
        assert tasks[0].title == "Do something"

    def test_multi_subtask(self, tmp_path):
        orch = self._make_orch(tmp_path)
        body = "Intro\n## subtask\nFirst task\nDetails 1\n## subtask\nSecond task\nDetails 2"
        issue = {"number": 2, "title": "Big feature", "body": body}
        tasks = orch._decompose(issue)
        assert len(tasks) == 2
        assert tasks[0].title == "First task"
        assert tasks[1].title == "Second task"

    def test_empty_body(self, tmp_path):
        orch = self._make_orch(tmp_path)
        issue = {"number": 3, "title": "No body", "body": None}
        tasks = orch._decompose(issue)
        assert len(tasks) == 1

    def test_idle_workers(self, tmp_path):
        orch = self._make_orch(tmp_path)
        assert set(orch.get_idle_workers()) == {"w1", "w2", "w3"}
