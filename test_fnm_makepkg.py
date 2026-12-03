"""Unit tests for the scripts/fnm-makepkg helper."""

import os
import shutil
import stat
import subprocess  # nosec B404
import tempfile
import unittest

REPO_DIR = os.path.dirname(os.path.abspath(__file__))
HELPER = os.path.join(REPO_DIR, "scripts", "fnm-makepkg")


class FnmMakepkgTests(unittest.TestCase):
    """Verify fnm-makepkg version selection, fallback, and error handling."""

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)
        self.bin = os.path.join(self.root, "bin")
        os.makedirs(self.bin)
        self.trace = os.path.join(self.root, "trace")
        self.env = os.environ.copy()
        self.env.pop("FNM", None)
        self.env["PATH"] = f"{self.bin}:{self.env.get('PATH', '')}"
        self.env["TRACE_FILE"] = self.trace
        self._write_exec(
            "makepkg",
            '#!/usr/bin/env bash\nprintf "makepkg:%s\\n" "$*" >> "$TRACE_FILE"\n',
        )
        self._write_exec(
            "fnm",
            '#!/usr/bin/env bash\nprintf "fnm:%s\\n" "$*" >> "$TRACE_FILE"\n'
            'while [[ $# -gt 0 && "$1" != "--" ]]; do shift; done\n'
            'shift\nexec "$@"\n',
        )

    def _write_exec(self, name, content):
        path = os.path.join(self.bin, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)
        os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
        return path

    @staticmethod
    def _write_file(path, content):
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)

    @staticmethod
    def _read_file(path):
        with open(path, "r", encoding="utf-8") as handle:
            return handle.read()

    def _run_helper(self, cwd, *args, extra_env=None):
        """Run fnm-makepkg in cwd with the isolated test environment."""
        run_env = dict(self.env)
        if extra_env:
            run_env.update(extra_env)
        return subprocess.run(  # nosec B603
            [HELPER, *args],
            cwd=cwd,
            env=run_env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_reads_node_version_file_and_forwards_makepkg_arguments(self):
        """Read .nvmrc version and forward all makepkg arguments."""
        project = os.path.join(self.root, "project")
        os.makedirs(project)
        self._write_file(
            os.path.join(project, ".nvmrc"),
            "\n  # project node\n v20.12.0 \n",
        )

        result = self._run_helper(project, "-sfi", "--noconfirm")

        self.assertEqual(result.returncode, 0, result.stderr)
        expected = [
            "fnm:exec --using=v20.12.0 --install-if-missing -- makepkg -sfi --noconfirm",
            "makepkg:-sfi --noconfirm",
        ]
        self.assertEqual(self._read_file(self.trace).splitlines(), expected)

    def test_node_version_file_takes_precedence(self):
        """Prefer .node-version over .nvmrc when both files exist."""
        project = os.path.join(self.root, "project")
        os.makedirs(project)
        self._write_file(os.path.join(project, ".nvmrc"), "18\n")
        self._write_file(os.path.join(project, ".node-version"), "22\n")

        result = self._run_helper(project, "--version")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--using=22", self._read_file(self.trace))

    def test_without_version_file_runs_makepkg_directly(self):
        """Run makepkg directly when no Node version file is present."""
        result = self._run_helper(self.root, "-s")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self._read_file(self.trace).splitlines(), ["makepkg:-s"])

    def test_bare_invocation_without_args_passes_through_to_makepkg(self):
        """Allow bare fnm-makepkg invocation with no arguments."""
        result = self._run_helper(self.root)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self._read_file(self.trace).splitlines(), ["makepkg:"])

    def test_empty_version_file_fails_without_running_makepkg(self):
        """Fail with exit 2 when the version file has no non-comment version."""
        project = os.path.join(self.root, "project")
        os.makedirs(project)
        self._write_file(os.path.join(project, ".node-version"), "# no version\n")

        result = self._run_helper(project, "-s")

        self.assertEqual(result.returncode, 2)
        self.assertIn("does not contain a Node.js version", result.stderr)
        self.assertFalse(os.path.exists(self.trace))

    def test_missing_fnm_fails_closed_for_versioned_package(self):
        """Fail with exit 127 when a version file is present but fnm is missing."""
        project = os.path.join(self.root, "project")
        os.makedirs(project)
        self._write_file(os.path.join(project, ".node-version"), "20\n")
        self.env["PATH"] = f"{self.bin}:/usr/bin:/bin"
        self.env["FNM"] = os.path.join(self.bin, "fnm")
        os.unlink(os.path.join(self.bin, "fnm"))

        result = self._run_helper(project, "-s")

        self.assertEqual(result.returncode, 127)
        self.assertIn("fnm is required", result.stderr)
        self.assertFalse(os.path.exists(self.trace))

    def test_exports_pacman_wrapper_by_default_and_preserves_override(self):
        """Route makepkg through pacman-wrapper unless PACMAN is already set."""
        self._write_exec("pacman-wrapper", "#!/usr/bin/env bash\nexit 0\n")
        self._write_exec(
            "makepkg",
            '#!/usr/bin/env bash\nprintf "PACMAN=%s\\n" "${PACMAN:-}" >> "$TRACE_FILE"\n',
        )
        self.env.pop("PACMAN", None)

        res_default = self._run_helper(self.root, "-sfi")
        self.assertEqual(res_default.returncode, 0, res_default.stderr)
        self.assertEqual(self._read_file(self.trace).splitlines(), ["PACMAN=pacman-wrapper"])

        res_override = self._run_helper(
            self.root,
            "-s",
            extra_env={"PACMAN": "custom-pacman"},
        )
        self.assertEqual(res_override.returncode, 0, res_override.stderr)
        self.assertEqual(
            self._read_file(self.trace).splitlines(),
            ["PACMAN=pacman-wrapper", "PACMAN=custom-pacman"],
        )


if __name__ == "__main__":
    unittest.main()
