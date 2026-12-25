import unittest

from update import complete, newest_missing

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


if __name__ == "__main__":
    unittest.main()
