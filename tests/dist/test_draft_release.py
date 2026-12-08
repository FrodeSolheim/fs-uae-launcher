"""Tests for the draft release script (build/draft-release), which the
release job of the dist workflow (.github/workflows/dist.yml) runs to put
the release files of a v<version> tag in a draft GitHub Release.

The script runs with a stand-in for the GitHub CLI (gh) that keeps the
releases of a pretend repository in a directory, so nothing reaches
GitHub. Run from the repository's root with:

  python3 -m unittest discover -s tests/dist -v
"""

import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

TEST_DIR = Path(__file__).resolve().parent
REPO_DIR = TEST_DIR.parents[1]
SCRIPT = REPO_DIR / "build" / "draft-release"

TAG = "v3.2.36"
CHANGELOG = """# Changelog

## 3.2.36 - 2026-12-10

### Added

- Something.

## 3.2.35 - 2025-09-18
"""
FILES = [
    "FS-UAE-Launcher_3.2.36_Linux_x86-64.tar.xz",
    "FS-UAE-Launcher_3.2.36_Windows_x86-64.zip",
    "fs-uae-launcher-3.2.36.tar.xz",
]

# A stand-in for gh's release commands. Each call is logged to $FAKE/log as a
# JSON list of its arguments. The releases are directories $FAKE/releases/<n>,
# each with release.json (tag, draft, title, notes) and the uploaded assets in
# assets/. Like GitHub, it makes a new release on every create, also when one
# with the same tag exists (several drafts can have the same tag). view and
# upload find a release by its tag, drafts too, as gh does; view fails with
# gh's "release not found" when there is none, and with the message in
# $FAKE/view-error, if it exists, instead. It prints $FAKE/view-warning, if it
# exists, on stderr first (as gh does with an update notice).
FAKE_GH = r"""#!/usr/bin/env python3
import json
import os
import shutil
import sys
from pathlib import Path

fake = Path(os.environ["FAKE"])
args = sys.argv[1:]
with (fake / "log").open("a") as f:
    f.write(json.dumps(args) + "\n")
releases = fake / "releases"
releases.mkdir(exist_ok=True)


def find(tag):
    for path in sorted(releases.iterdir()):
        if json.loads((path / "release.json").read_text())["tag"] == tag:
            return path
    return None


def upload(path, files):
    (path / "assets").mkdir(exist_ok=True)
    for name in files:
        target = path / "assets" / os.path.basename(name)
        if target.exists() and "--clobber" not in args:
            sys.exit(f"asset under the same name already exists: {target.name}")
        shutil.copyfile(name, target)


if args[:2] == ["release", "view"]:
    if (fake / "view-warning").exists():
        print((fake / "view-warning").read_text(), file=sys.stderr)
    if (fake / "view-error").exists():
        sys.exit((fake / "view-error").read_text())
    path = find(args[2])
    if path is None:
        sys.exit("release not found")
    release = json.loads((path / "release.json").read_text())
    assert args[3:] == ["--json", "isDraft", "--jq", ".isDraft"], args
    print("true" if release["draft"] else "false")
elif args[:2] == ["release", "create"]:
    tag, rest = args[2], args[3:]
    release = {"tag": tag, "draft": False, "verify_tag": False}
    files = []
    while rest:
        arg = rest.pop(0)
        if arg == "--draft":
            release["draft"] = True
        elif arg == "--verify-tag":
            release["verify_tag"] = True
        elif arg in ("--title", "--notes"):
            release[arg[2:]] = rest.pop(0)
        elif arg.startswith("-"):
            sys.exit(f"unknown option {arg}")
        else:
            files.append(arg)
    path = releases / str(len(list(releases.iterdir())) + 1)
    path.mkdir()
    (path / "release.json").write_text(json.dumps(release))
    upload(path, files)
elif args[:2] == ["release", "upload"]:
    path = find(args[2])
    if path is None:
        sys.exit("release not found")
    upload(path, [arg for arg in args[3:] if not arg.startswith("-")])
else:
    sys.exit(f"the stand-in gh does not know: {args}")
"""


class DraftReleaseTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory(prefix="draft-release-test-")
        self.addCleanup(temp.cleanup)
        self.temp_dir = Path(temp.name)
        self.fake = self.temp_dir / "fake"
        self.fake.mkdir()
        bin_dir = self.temp_dir / "bin"
        bin_dir.mkdir()
        (bin_dir / "gh").write_text(FAKE_GH)
        (bin_dir / "gh").chmod(0o755)
        self.env = {
            **os.environ,
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "FAKE": str(self.fake),
            "GITHUB_SERVER_URL": "https://github.com",
            "GITHUB_REPOSITORY": "FrodeSolheim/fs-uae-launcher",
        }
        self.changelog = self.temp_dir / "CHANGELOG.md"
        self.changelog.write_text(CHANGELOG)
        self.env["CHANGELOG_FILE"] = str(self.changelog)
        self.files = self.temp_dir / "release"
        self.files.mkdir()
        for name in FILES:
            (self.files / name).write_text(f"contents of {name}\n")
        self.write_checksums()

    def write_checksums(self) -> None:
        lines = [
            f"{hashlib.sha256((self.files / name).read_bytes()).hexdigest()}"
            f"  {name}\n"
            for name in FILES
        ]
        (self.files / "SHA256SUMS").write_text("".join(lines))

    def run_script(self, tag: str = TAG) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(SCRIPT), tag, str(self.files)],
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )

    def releases(self) -> list[dict[str, object]]:
        """The releases of the pretend repository, each with its assets'
        names and contents."""
        found: list[dict[str, object]] = []
        releases_dir = self.fake / "releases"
        if not releases_dir.exists():
            return found
        for path in sorted(releases_dir.iterdir()):
            release = json.loads((path / "release.json").read_text())
            assets_dir = path / "assets"
            release["assets"] = (
                {
                    asset.name: asset.read_text()
                    for asset in assets_dir.iterdir()
                }
                if assets_dir.exists()
                else {}
            )
            found.append(release)
        return found

    def gh_calls(self) -> list[list[str]]:
        log = self.fake / "log"
        if not log.exists():
            return []
        return [json.loads(line) for line in log.read_text().splitlines()]

    def expected_assets(self) -> dict[str, str]:
        return {
            name: (self.files / name).read_text()
            for name in [*FILES, "SHA256SUMS"]
        }

    def test_a_new_tag_gets_a_draft_release_with_every_file(self) -> None:
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        releases = self.releases()
        self.assertEqual(len(releases), 1)
        release = releases[0]
        self.assertEqual(release["tag"], TAG)
        self.assertIs(release["draft"], True)
        self.assertIs(release["verify_tag"], True)
        self.assertEqual(release["title"], "FS-UAE Launcher 3.2.36")
        self.assertIn(
            "[CHANGELOG.md](https://github.com/FrodeSolheim/fs-uae-launcher/"
            "blob/v3.2.36/CHANGELOG.md#3236---2026-12-10)",
            str(release["notes"]),
        )
        self.assertEqual(release["assets"], self.expected_assets())

    def test_running_again_replaces_the_files_of_the_draft(self) -> None:
        self.assertEqual(self.run_script().returncode, 0)
        # The maintainer edits the draft; then the workflow is run again,
        # with new files.
        release_json = self.fake / "releases" / "1" / "release.json"
        release = json.loads(release_json.read_text())
        release["notes"] = "Edited by hand."
        release_json.write_text(json.dumps(release))
        (self.files / FILES[0]).write_text("made again\n")
        self.write_checksums()

        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        releases = self.releases()
        self.assertEqual(len(releases), 1, "a second release was made")
        self.assertIs(releases[0]["draft"], True)
        self.assertEqual(releases[0]["notes"], "Edited by hand.")
        self.assertEqual(releases[0]["assets"], self.expected_assets())
        self.assertIn(
            "Replaced the files of the draft release v3.2.36", result.stdout
        )

    def test_a_warning_from_gh_does_not_stop_the_update(self) -> None:
        self.assertEqual(self.run_script().returncode, 0)
        (self.fake / "view-warning").write_text(
            "A new release of gh is available"
        )
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(self.releases()), 1)
        self.assertIn(
            "Replaced the files of the draft release v3.2.36", result.stdout
        )

    def test_the_changelog_link_is_to_the_repository_of_gh_repo(self) -> None:
        self.env["GH_REPO"] = "someone/fs-uae-launcher-fork"
        self.assertEqual(self.run_script().returncode, 0)
        self.assertIn(
            "https://github.com/someone/fs-uae-launcher-fork/blob/v3.2.36/"
            "CHANGELOG.md#3236---2026-12-10)",
            str(self.releases()[0]["notes"]),
        )

    def test_the_changelog_link_is_to_the_heading_the_version_has(
        self,
    ) -> None:
        self.changelog.write_text(
            "# Changelog\n\n## 3.2.36 (unreleased)\n\n## 3.2.35 - 2025-09-18\n"
        )
        self.assertEqual(self.run_script().returncode, 0)
        self.assertIn(
            "/v3.2.36/CHANGELOG.md#3236-unreleased)",
            str(self.releases()[0]["notes"]),
        )

    def test_the_changelog_link_is_to_the_file_without_a_heading_for_the_version(
        self,
    ) -> None:
        # 3.2.360 is not 3.2.36.
        self.changelog.write_text(
            "# Changelog\n\n## 3.2.360\n\n## 3.2.35 - 2025-09-18\n"
        )
        self.assertEqual(self.run_script().returncode, 0)
        self.assertIn(
            "/blob/v3.2.36/CHANGELOG.md)", str(self.releases()[0]["notes"])
        )

    def test_the_changelog_link_is_to_the_file_when_there_is_no_changelog(
        self,
    ) -> None:
        self.changelog.unlink()
        self.assertEqual(self.run_script().returncode, 0)
        self.assertIn(
            "/blob/v3.2.36/CHANGELOG.md)", str(self.releases()[0]["notes"])
        )

    def test_a_published_release_is_not_changed(self) -> None:
        self.assertEqual(self.run_script().returncode, 0)
        release_json = self.fake / "releases" / "1" / "release.json"
        release = json.loads(release_json.read_text())
        release["draft"] = False
        release_json.write_text(json.dumps(release))
        before = self.releases()
        (self.files / FILES[0]).write_text("made again\n")
        self.write_checksums()

        result = self.run_script()
        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "Error: the release v3.2.36 is already published; its files are "
            "not replaced",
            result.stderr,
        )
        self.assertEqual(self.releases(), before)

    def test_a_failed_lookup_makes_no_release(self) -> None:
        (self.fake / "view-error").write_text("HTTP 401: Bad credentials")
        result = self.run_script()
        self.assertEqual(result.returncode, 1)
        self.assertIn("HTTP 401: Bad credentials", result.stderr)
        self.assertIn(
            "Error: could not look up the release v3.2.36", result.stderr
        )
        self.assertEqual(self.releases(), [])

    def test_files_that_do_not_match_sha256sums_are_not_uploaded(self) -> None:
        (self.files / FILES[1]).write_text(
            "changed after SHA256SUMS was written\n"
        )
        result = self.run_script()
        self.assertEqual(result.returncode, 1)
        self.assertIn(f"{FILES[1]}: FAILED", result.stdout + result.stderr)
        self.assertEqual(self.gh_calls(), [])

    def test_a_file_that_is_not_in_sha256sums_is_not_uploaded(self) -> None:
        (self.files / "notes.txt").write_text("not a release file\n")
        result = self.run_script()
        self.assertEqual(result.returncode, 1)
        self.assertIn("are not the ones SHA256SUMS lists", result.stderr)
        self.assertEqual(self.gh_calls(), [])

    def test_a_directory_without_sha256sums_fails(self) -> None:
        (self.files / "SHA256SUMS").unlink()
        result = self.run_script()
        self.assertEqual(result.returncode, 1)
        self.assertIn("SHA256SUMS", result.stderr)
        self.assertEqual(self.gh_calls(), [])


if __name__ == "__main__":
    unittest.main()
