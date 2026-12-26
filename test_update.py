import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from update import complete, newest_missing

UPDATE = Path(__file__).resolve().parent / "update.py"

PLATFORMS = [
    "macosx_10_12_x86_64",
    "macosx_11_0_arm64",
    "manylinux2014_aarch64.manylinux_2_17_aarch64",
    "manylinux2014_x86_64.manylinux_2_17_x86_64",
    "musllinux_1_2_aarch64",
    "musllinux_1_2_x86_64",
    "win_amd64",
]


def files(
    version: str, platforms: list[str] = PLATFORMS, yanked: bool | str = False
) -> list[dict]:
    return [
        {"filename": f"guardlint-{version}-py3-none-{platform}.whl", "yanked": yanked}
        for platform in platforms
    ]


class Update(unittest.TestCase):
    def test_only_releases_count(self) -> None:
        index = {
            "files": [
                *files("0.10.0"),
                *files("0.2.0"),
                *files("0.3.0.dev1"),
                {"filename": "guardlint-0.4.0.tar.gz", "yanked": False},
                *files("0.5.0", yanked="broken"),
            ]
        }
        self.assertEqual(complete(index), ["0.2.0", "0.10.0"])

    def test_waits_for_the_package_of_every_system(self) -> None:
        for platform in PLATFORMS:
            others = [other for other in PLATFORMS if other != platform]
            with self.subTest(without=platform):
                index = {"files": files("0.2.0") + files("0.3.0", others)}
                self.assertEqual(complete(index), ["0.2.0"])

    def test_adds_only_the_newest_version(self) -> None:
        versions = ["0.1.0", "0.2.0", "0.3.0", "0.10.0"]
        self.assertEqual(newest_missing(versions, "0.2.0", {"v0.2.0"}), "0.10.0")
        self.assertIsNone(newest_missing(versions, "0.10.0", {"v0.10.0"}))

    def test_adds_the_current_version_when_it_has_no_tag(self) -> None:
        self.assertEqual(newest_missing(["0.2.0"], "0.2.0", set()), "0.2.0")

    def test_never_goes_back(self) -> None:
        self.assertIsNone(newest_missing(["0.1.0"], "0.2.0", {"v0.2.0"}))
        self.assertIsNone(newest_missing([], "0.2.0", {"v0.2.0"}))


class Apply(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.git("init")
        # As on GitHub's Windows machines, whatever this one is.
        self.git("config", "core.autocrlf", "true")
        self.write("pyproject.toml", 'dependencies = ["guardlint==0.2.0"]\r\n')
        self.write("README.md", "  rev: v0.2.0\r\n")
        self.git("add", ".")
        self.git("commit", "--message", "Start")

    def write(self, name: str, text: str) -> None:
        (self.folder / name).write_text(text, encoding="utf-8", newline="")

    def run_in_folder(self, *command: str) -> str:
        names = ("GIT_AUTHOR", "GIT_COMMITTER")
        identity = {f"{name}_NAME": "Test" for name in names} | {
            f"{name}_EMAIL": "test@example.com" for name in names
        }
        return subprocess.run(
            command,
            cwd=self.folder,
            env=os.environ | identity,
            check=True,
            stdout=subprocess.PIPE,
            text=True,
        ).stdout

    def git(self, *arguments: str) -> str:
        return self.run_in_folder("git", *arguments)

    def test_commits_and_tags_a_new_version(self) -> None:
        self.run_in_folder(sys.executable, str(UPDATE), "apply", "0.3.0")
        self.assertIn("guardlint==0.3.0", self.git("show", "v0.3.0:pyproject.toml"))
        self.assertIn("rev: v0.3.0", self.git("show", "v0.3.0:README.md"))
        self.assertEqual(self.git("rev-list", "--count", "v0.3.0").strip(), "2")

    def test_only_tags_the_current_version(self) -> None:
        self.run_in_folder(sys.executable, str(UPDATE), "apply", "0.2.0")
        self.assertEqual(self.git("rev-list", "--count", "v0.2.0").strip(), "1")


if __name__ == "__main__":
    unittest.main()
