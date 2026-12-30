"""Exercise a fork migration without network access or real user repositories."""
from pathlib import Path
import runpy
import tempfile
import unittest

import pygit2

import build

checkout = runpy.run_path(str(build.ROOT / "cmake/checkout.py"))["checkout"]


class ForkCheckout(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=build.WORK)
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.dest = root / "checkout"
        self.source = root / "official"
        self.fork = root / "fork"
        repo = pygit2.init_repository(self.source, initial_head="main")
        try:
            self.base = self.commit(repo, "base")
        finally:
            repo.free()
        checkout(str(self.source), "main", str(self.base), self.dest)
        repo = pygit2.clone_repository(str(self.source), self.fork)
        try:
            repo.create_branch("win-recomp", repo[self.base])
            repo.checkout("refs/heads/win-recomp")
            self.tip = self.commit(repo, "fork")
        finally:
            repo.free()

    @staticmethod
    def commit(repo, value):
        sig = pygit2.Signature("Test", "test@example.org")
        (Path(repo.workdir) / "file").write_text(value)
        repo.index.add("file")
        repo.index.write()
        parents = [] if repo.head_is_unborn else [repo.head.target]
        return repo.create_commit("HEAD", sig, sig, value, repo.index.write_tree(), parents)

    def migrate(self):
        checkout(str(self.fork), "win-recomp", str(self.tip), self.dest)

    def test_preserve_main_and_remote(self):
        self.migrate()
        self.migrate()
        repo = pygit2.Repository(self.dest)
        try:
            self.assertEqual(repo.head.target, self.tip)
            self.assertEqual(repo.branches["main"].target, self.base)
            self.assertEqual(Path(repo.remotes["origin"].url), self.source)
            self.assertEqual(Path(repo.remotes["win-recomp"].url), self.fork)
        finally:
            repo.free()

    def test_local_edits_survive(self):
        path = self.dest / "file"
        path.write_text("private")
        with self.assertRaisesRegex(SystemExit, "dirty checkout"):
            self.migrate()
        self.assertEqual(path.read_text(), "private")

    def test_unpublished_history_survives(self):
        repo = pygit2.Repository(self.dest)
        try:
            local = self.commit(repo, "my work")
        finally:
            repo.free()
        with self.assertRaisesRegex(SystemExit, "outside"):
            self.migrate()
        repo = pygit2.Repository(self.dest)
        try:
            self.assertEqual(repo.head.target, local)
        finally:
            repo.free()

    def test_older_pin_keeps_newer_branch(self):
        other = self.dest.parent / "other"
        checkout(str(self.fork), "win-recomp", str(self.tip), other)
        checkout(str(self.fork), "win-recomp", str(self.base), other)
        repo = pygit2.Repository(other)
        try:
            self.assertEqual(repo.head.target, self.base)
            self.assertEqual(repo.branches["win-recomp"].target, self.tip)
        finally:
            repo.free()
