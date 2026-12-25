"""Moves this repository to the newest version of guardlint on PyPI.

`update.py find` prints that version, or nothing when it is tagged here already.
`update.py apply 1.2.3` commits and tags it, without asking PyPI again. Neither pushes.

Only the newest version is added. One that was replaced before this ran gets no tag, so a broken
version can't stand in the way of the one that fixes it.
"""

import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

INDEX = "https://pypi.org/simple/guardlint/"
PIN = re.compile(r'(?<="guardlint==)\d+\.\d+\.\d+(?=")')
REV = re.compile(r"(?<=rev: v)\d+\.\d+\.\d+")
# Trial versions, such as 0.3.0.dev1, don't match.
WHEEL = re.compile(r"guardlint-(\d+\.\d+\.\d+)-py3-none-(.+)\.whl")
# What guardlint's package.yml builds. PyPI gets the files one at a time, and a version that lacks one
# would fail on that system. When guardlint drops a system, remove it here too.
SYSTEMS = {
    "Linux on x86-64": r"manylinux.*_x86_64",
    "Linux on ARM": r"manylinux.*_aarch64",
    "Alpine on x86-64": r"musllinux.*_x86_64",
    "Alpine on ARM": r"musllinux.*_aarch64",
    "macOS on x86-64": r"macosx.*_x86_64",
    "macOS on ARM": r"macosx.*_arm64",
    "Windows on x86-64": r"win_amd64",
}


def parse(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def complete(index: dict) -> list[str]:
    """The released versions with a ready-built package for every system, oldest first."""
    platforms: dict[str, list[str]] = {}
    for file in index["files"]:
        match = WHEEL.fullmatch(file["filename"])
        if match and not file.get("yanked"):
            platforms.setdefault(match[1], []).append(match[2])
    versions = []
    for version in sorted(platforms, key=parse):
        lacking = [
            system
            for system, pattern in SYSTEMS.items()
            if not any(re.fullmatch(pattern, name) for name in platforms[version])
        ]
        if lacking:
            print(f"{version} has no package for {', '.join(lacking)}", file=sys.stderr)
        else:
            versions.append(version)
    return versions


def newest_missing(versions: list[str], current: str, tags: set[str]) -> str | None:
    """The newest version, unless it is tagged or older than the current one."""
    if not versions:
        return None
    newest = max(versions, key=parse)
    if f"v{newest}" in tags or parse(newest) < parse(current):
        return None
    return newest


def replace(path: Path, pattern: re.Pattern[str], version: str) -> None:
    text, count = pattern.subn(version, path.read_text(encoding="utf-8"))
    if count == 0:
        raise SystemExit(f"{path} does not name a version of guardlint")
    path.write_text(text, encoding="utf-8", newline="\n")


def git(*arguments: str) -> str:
    return subprocess.run(
        ["git", *arguments], check=True, stdout=subprocess.PIPE, text=True
    ).stdout


def find() -> None:
    request = urllib.request.Request(
        INDEX, headers={"Accept": "application/vnd.pypi.simple.v1+json"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        versions = complete(json.load(response))
    current = PIN.search(Path("pyproject.toml").read_text(encoding="utf-8"))
    if current is None:
        raise SystemExit("pyproject.toml does not name a version of guardlint")
    version = newest_missing(versions, current[0], set(git("tag").split()))
    if version is not None:
        print(version)


def apply(version: str) -> None:
    replace(Path("pyproject.toml"), PIN, version)
    replace(Path("README.md"), REV, version)
    # The current version has nothing to commit when only its tag is missing.
    if git("status", "--porcelain", "--untracked-files=no"):
        git("commit", "--all", "--message", f"guardlint {version}")
    git("tag", f"v{version}")


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["find"]:
            find()
        case ["apply", version] if re.fullmatch(r"\d+\.\d+\.\d+", version):
            apply(version)
        case _:
            raise SystemExit(__doc__)
