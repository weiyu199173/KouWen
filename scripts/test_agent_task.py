import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from scripts import agent_task as task


class ClaimTests(unittest.TestCase):
    def test_free_topics_and_atomic_claim(self):
        with tempfile.TemporaryDirectory() as root:
            previous = os.getcwd()
            os.chdir(root)
            try:
                self.exercise()
            finally:
                os.chdir(previous)

    def exercise(self):
        git = task.git
        git("init", "-q", "-b", "main")
        git("config", "user.name", "Test")
        git("config", "user.email", "test@example.invalid")
        git("commit", "--allow-empty", "-qm", "base")
        base = git("rev-parse", "HEAD")
        git("init", "--bare", "-q", "remote.git")
        git("remote", "add", "origin", "remote.git")
        git("push", "-q", "origin", "main")
        barrier = Barrier(2)

        def sync(*args):
            if args[0] == "push":
                barrier.wait(timeout=10)
            return git(*args)

        def attempt(agent):
            branch = f"agent/{agent}/issue-1"
            try:
                return branch, task.reserve(branch, base)
            except subprocess.CalledProcessError:
                return None

        with patch.object(task, "git", sync), ThreadPoolExecutor(2) as pool:
            winners = list(filter(None, pool.map(attempt, ["one", "two"])))
        self.assertEqual(len(winners), 1)
        branch, marker = winners[0]
        self.assertEqual(len(git("ls-remote", "origin", "refs/heads/agent/*").splitlines()), 1)
        with self.assertRaises(SystemExit):
            task.reserve("agent/three/issue-1", base)
        git("switch", "-q", "--detach", marker)
        Path("ok").mkdir()
        Path("ok/file").touch()
        git("add", "ok")
        git("commit", "-qm", "allowed")
        task.check(branch, base, "HEAD")
        with self.assertRaises(SystemExit):
            task.check("agent/three/issue-1", base, "HEAD")
        git("mv", "ok/file", "other")
        git("commit", "-qm", "outside")
        task.check(branch, base, "HEAD")
        task.check("agent/one/independent-fix", base, "HEAD")
        task.check("agent/one/issue-33", base, "HEAD")
        with self.assertRaises(SystemExit):
            task.check("main", base, "HEAD")
