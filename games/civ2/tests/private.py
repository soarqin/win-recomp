"""One private snapshot per verification suite, independent working profiles."""
import hashlib
import os
import shutil

from common import replay
from common.assets import stage_binary
from games.civ2.generate import package_assets


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").digest()


class Snapshot:
    def __init__(self, exe, game, work):
        # Never link to a user's files or the live build tree. The snapshot
        # is local to one build invocation. Only the copy can supply links.
        self.folder = replay.directory(work, "snapshot-")
        stage_binary(exe, self.folder)
        assets = self.folder / "game"
        assets.mkdir()
        package_assets(game, assets)
        self.files = []
        self.shared = {}
        for p in self.folder.rglob("*"):
            if not p.is_file():
                continue
            rel = p.relative_to(self.folder)
            if p.suffix.lower() == ".sav" and p.name.lower() != "tutorial.sav":
                continue
            if p.name.lower() == "hallfame.dat":
                continue
            if p.name == exe.name or p.suffix.lower() in (".exe", ".dll", ".avi", ".wav", ".gif", ".bin"):
                self.shared[p] = digest(p)
            self.files.append((p, rel))

    def stage(self, run, events):
        text = events.upper().replace("\\", "/")
        folders = set()
        for p, rel in self.files:
            if len(rel.parts) >= 3 and rel.parts[1].lower() == "scenario":
                if "SCENARIO/" + rel.parts[2].upper() + "/" not in text:
                    continue
            dst = run / rel
            if dst.parent not in folders:
                dst.parent.mkdir(parents=True, exist_ok=True)
                folders.add(dst.parent)
            if p in self.shared:
                try:
                    os.link(p, dst)
                    continue
                except OSError:
                    pass
            shutil.copy(p, dst)

    def check(self):
        for path, original in self.shared.items():
            if digest(path) != original:
                raise AssertionError(f"Shared immutable resource was modified: {path}")


snapshot = None
