import os
import shutil
import subprocess
import tempfile
import unittest

REPO_DIR = os.path.dirname(os.path.abspath(__file__))
BUMP_SCRIPT = os.path.join(REPO_DIR, "scripts", "bump-version.sh")

VERSIONED_FILES = [
    "PKGBUILD",
    ".SRCINFO",
    "Makefile",
    "paru-wrapper",
    "man1/paru-wrapper.1",
    "README.md",
]


class TestBumpVersion(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.repo = os.path.join(self.tmpdir.name, "repo")
        os.makedirs(self.repo)
        os.makedirs(os.path.join(self.repo, "man1"))
        for rel in VERSIONED_FILES + ["paru-wrapper.install"]:
            shutil.copy2(os.path.join(REPO_DIR, rel), os.path.join(self.repo, rel))

    def tearDown(self):
        self.tmpdir.cleanup()

    def _init_git(self, initial_tag="v1.2.4"):
        self._git("init", "-b", "main")
        self._git("config", "user.name", "Test User")
        self._git("config", "user.email", "test@example.com")
        self._git("add", "-A")
        self._git("commit", "-m", "chore: initial snapshot")
        if initial_tag:
            self._git("tag", "-a", initial_tag, "-m", f"Release {initial_tag}")

    def _git(self, *args):
        return subprocess.run(
            ["git", *args],
            cwd=self.repo,
            check=True,
            capture_output=True,
            text=True,
        )

    def _commit(self, msg):
        self._git("commit", "--allow-empty", "-m", msg)

    def _run_bump(self, *args, env=None):
        run_env = os.environ.copy()
        if env:
            run_env.update(env)
        return subprocess.run(
            ["bash", BUMP_SCRIPT, "--repo-dir", self.repo, *args],
            env=run_env,
            capture_output=True,
            text=True,
        )

    def _read(self, rel):
        with open(os.path.join(self.repo, rel), "r", encoding="utf-8") as f:
            return f.read()

    def _assert_all_files_at_version(self, ver):
        self.assertIn(f"pkgver={ver}\n", self._read("PKGBUILD"))
        self.assertIn("pkgrel=1\n", self._read("PKGBUILD"))
        self.assertIn(f"\tpkgver = {ver}\n", self._read(".SRCINFO"))
        self.assertIn("\tpkgrel = 1\n", self._read(".SRCINFO"))
        self.assertIn(
            f"source = paru-wrapper-{ver}.tar.gz::https://github.com/Vikyek/paru-wrapper/archive/refs/tags/v{ver}.tar.gz",
            self._read(".SRCINFO"),
        )
        self.assertIn(f"VERSION = {ver}\n", self._read("Makefile"))
        self.assertIn(f'echo "paru-wrapper {ver}"', self._read("paru-wrapper"))
        self.assertIn(f'"paru-wrapper {ver}"', self._read("man1/paru-wrapper.1"))
        self.assertTrue(self._read("README.md").startswith(f"# paru-wrapper (v{ver})\n"))

    def test_explicit_patch_updates_all_files_and_resets_pkgrel(self):
        pkgbuild_path = os.path.join(self.repo, "PKGBUILD")
        with open(pkgbuild_path, "r", encoding="utf-8") as f:
            content = f.read().replace("pkgrel=1", "pkgrel=4")
        with open(pkgbuild_path, "w", encoding="utf-8") as f:
            f.write(content)

        res = self._run_bump("patch")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("Target version: 1.2.5", res.stdout)
        self._assert_all_files_at_version("1.2.5")

    def test_explicit_minor_bump(self):
        res = self._run_bump("minor")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("Target version: 1.3.0", res.stdout)
        self._assert_all_files_at_version("1.3.0")

    def test_explicit_major_bump(self):
        res = self._run_bump("major")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("Target version: 2.0.0", res.stdout)
        self._assert_all_files_at_version("2.0.0")

    def test_dry_run_leaves_all_files_untouched(self):
        before = {rel: self._read(rel) for rel in VERSIONED_FILES}
        res = self._run_bump("--dry-run", "minor")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("Target version: 1.3.0", res.stdout)
        self.assertIn("Dry-run enabled", res.stdout)
        for rel in VERSIONED_FILES:
            self.assertEqual(self._read(rel), before[rel], msg=f"{rel} was modified during --dry-run")

    def test_auto_mode_fix_perf_refactor_bumps_patch(self):
        self._init_git()
        self._commit("fix(cli): handle edge case")
        res = self._run_bump("auto")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("Detected bump: patch", res.stdout)
        self._assert_all_files_at_version("1.2.5")

    def test_auto_mode_feat_bumps_minor(self):
        self._init_git()
        self._commit("fix: small bug")
        self._commit("feat(plugins): add new hook")
        res = self._run_bump("auto")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("Detected bump: minor", res.stdout)
        self._assert_all_files_at_version("1.3.0")

    def test_auto_mode_breaking_bang_bumps_major(self):
        self._init_git()
        self._commit("feat!: drop legacy flag")
        res = self._run_bump("auto")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("Detected bump: major", res.stdout)
        self._assert_all_files_at_version("2.0.0")

    def test_auto_mode_breaking_change_footer_bumps_major(self):
        self._init_git()
        self._commit("refactor: rework config\n\nBREAKING CHANGE: renamed env var")
        res = self._run_bump("auto")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("Detected bump: major", res.stdout)
        self._assert_all_files_at_version("2.0.0")

    def test_auto_mode_skips_when_head_is_already_tagged(self):
        self._init_git(initial_tag="v1.2.4")
        res = self._run_bump("auto")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("Skipping auto-bump: HEAD is already tagged", res.stdout)
        self._assert_all_files_at_version("1.2.4")

    def test_auto_mode_skips_chore_release_commit(self):
        self._init_git(initial_tag="v1.2.3")
        self._commit("chore(release): bump version to v1.2.4")
        res = self._run_bump("auto")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("Skipping auto-bump: HEAD commit", res.stdout)
        self._assert_all_files_at_version("1.2.4")

    def test_auto_mode_skips_non_bump_commits(self):
        self._init_git()
        self._commit("docs: clarify readme")
        res = self._run_bump("auto")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("Skipping auto-bump: no bump-worthy commits", res.stdout)
        self._assert_all_files_at_version("1.2.4")

    def test_srcinfo_fallback_without_makepkg(self):
        os.remove(os.path.join(self.repo, "paru-wrapper.install"))
        res = self._run_bump("patch")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self._assert_all_files_at_version("1.2.5")


if __name__ == "__main__":
    unittest.main()
