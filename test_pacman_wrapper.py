"""Unit tests for pacman-wrapper fnm virtual dependency injection."""

import os
import shutil
import stat
import subprocess  # nosec B404
import tempfile
import unittest

REPO_DIR = os.path.dirname(os.path.abspath(__file__))
PACMAN_WRAPPER = os.path.join(REPO_DIR, "pacman-wrapper")


class PacmanWrapperFnmTests(unittest.TestCase):
    """Verify pacman-wrapper injects versioned --assume-installed flags."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmpdir, True)
        self.bin_dir = os.path.join(self.tmpdir, "bin")
        self.sys_bin_dir = os.path.join(self.tmpdir, "sysbin")
        os.makedirs(self.bin_dir)
        os.makedirs(self.sys_bin_dir)
        for tool in ("bash", "cat", "ps", "tr", "dirname", "cut", "getent", "mktemp", "tee", "mv"):
            resolved = shutil.which(tool)
            if resolved:
                os.symlink(resolved, os.path.join(self.sys_bin_dir, tool))
        self.trace_path = os.path.join(self.tmpdir, "pacman.trace")
        self.fake_pacman = os.path.join(self.bin_dir, "real-pacman")
        self._make_script(
            self.fake_pacman,
            '#!/usr/bin/env bash\nprintf "%s\\n" "$*" > "$PACMAN_TRACE"\n',
        )
        with open(PACMAN_WRAPPER, "r", encoding="utf-8") as src:
            wrapper_src = src.read()
        self.wrapper_copy = os.path.join(self.tmpdir, "pacman-wrapper")
        with open(self.wrapper_copy, "w", encoding="utf-8") as dst:
            dst.write(wrapper_src.replace("/usr/bin/pacman", self.fake_pacman))
        os.chmod(self.wrapper_copy, stat.S_IRWXU)

        self.env = {
            "PATH": f"{self.bin_dir}:{self.sys_bin_dir}",
            "HOME": self.tmpdir,
            "PACMAN_TRACE": self.trace_path,
        }

    @staticmethod
    def _make_script(path, body):
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        os.chmod(path, stat.S_IRWXU)

    def _run_wrapper(self, *args, extra_env=None):
        run_env = dict(self.env)
        if extra_env:
            run_env.update(extra_env)
        return subprocess.run(  # nosec B603
            [self.wrapper_copy, *args],
            env=run_env,
            capture_output=True,
            text=True,
            check=False,
        )

    def _trace(self):
        with open(self.trace_path, "r", encoding="utf-8") as handle:
            return handle.read().strip()

    def test_sync_injects_versioned_assume_installed_flags(self):
        """Inject name=version for detected fnm, node (v22 Jod), npm, and pnpm."""
        self._make_script(
            os.path.join(self.bin_dir, "fnm"),
            '#!/usr/bin/env bash\necho "fnm 1.39.0"\n',
        )
        self._make_script(
            os.path.join(self.bin_dir, "node"),
            '#!/usr/bin/env bash\necho "v22.14.0"\n',
        )
        self._make_script(
            os.path.join(self.bin_dir, "npm"),
            '#!/usr/bin/env bash\necho "10.9.2"\n',
        )
        self._make_script(
            os.path.join(self.bin_dir, "pnpm"),
            '#!/usr/bin/env bash\necho "10.0.0"\n',
        )

        res = self._run_wrapper("-Syu", "eslint")

        self.assertEqual(res.returncode, 0, res.stderr)
        expected = (
            "--assume-installed=fnm=1.39.0 "
            "--assume-installed=nodejs=22.14.0 "
            "--assume-installed=nodejs-lts-jod=22.14.0 "
            "--assume-installed=npm=10.9.2 "
            "--assume-installed=pnpm=10.0.0 "
            "-Syu eslint"
        )
        self.assertEqual(self._trace(), expected)

    def test_deptest_and_opt_out_skip_assume_installed(self):
        """Never pass --assume-installed on -T/--deptest or when opted out."""
        self._make_script(
            os.path.join(self.bin_dir, "node"),
            '#!/usr/bin/env bash\necho "v22.14.0"\n',
        )

        res_deptest = self._run_wrapper("-T", "nodejs")
        self.assertEqual(res_deptest.returncode, 0, res_deptest.stderr)
        self.assertEqual(self._trace(), "-T nodejs")

        res_optout = self._run_wrapper(
            "-S",
            "nodejs",
            extra_env={"PARU_WRAPPER_FNM_INTEGRATION": "false"},
        )
        self.assertEqual(res_optout.returncode, 0, res_optout.stderr)
        self.assertEqual(self._trace(), "-S nodejs")

    def test_non_jod_node_omits_jod_and_unreadable_or_failing_tools_are_skipped(self):
        """Omit Jod for non-v22 Node and skip failing or unreadable tools."""
        self._make_script(
            os.path.join(self.bin_dir, "fnm"),
            '#!/usr/bin/env bash\necho "unknown version"\n',
        )
        self._make_script(
            os.path.join(self.bin_dir, "node"),
            '#!/usr/bin/env bash\necho "v24.1.0-nightly"\n',
        )
        self._make_script(
            os.path.join(self.bin_dir, "npm"),
            "#!/usr/bin/env bash\nexit 0\n",
        )
        self._make_script(
            os.path.join(self.bin_dir, "pnpm"),
            '#!/usr/bin/env bash\necho "10.0.0"\nexit 1\n',
        )

        res = self._run_wrapper("--upgrade", "pkg.tar.zst")

        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(
            self._trace(),
            "--assume-installed=nodejs=24.1.0 --upgrade pkg.tar.zst",
        )


if __name__ == "__main__":
    unittest.main()
