import unittest
from unittest.mock import patch, MagicMock
import subprocess
import urllib.request
import json
import update_localrepo_aur

class TestUpdateMkvpkgAur(unittest.TestCase):

    def setUp(self):
        update_localrepo_aur.clear_installed_cache()

    def tearDown(self):
        update_localrepo_aur.clear_installed_cache()

    @patch('update_localrepo_aur.subprocess.check_output')
    def test_run_cmd_success(self, mock_check_output):
        mock_check_output.return_value = "output\n"
        result = update_localrepo_aur.run_cmd(["echo", "output"])
        self.assertEqual(result, "output")
        mock_check_output.assert_called_once_with(["echo", "output"], text=True)

    @patch('update_localrepo_aur.subprocess.check_output')
    def test_run_cmd_failure(self, mock_check_output):
        mock_check_output.side_effect = subprocess.CalledProcessError(1, ["cmd"])
        result = update_localrepo_aur.run_cmd(["cmd"])
        self.assertEqual(result, "")
        mock_check_output.assert_called_once_with(["cmd"], text=True)

    @patch('update_localrepo_aur.subprocess.check_output')
    def test_run_cmd_file_not_found(self, mock_check_output):
        mock_check_output.side_effect = FileNotFoundError("Command not found")
        result = update_localrepo_aur.run_cmd(["cmd"])
        self.assertEqual(result, "")
        mock_check_output.assert_called_once_with(["cmd"], text=True)

    @patch('update_localrepo_aur.subprocess.check_output')
    def test_run_cmd_subprocess_error(self, mock_check_output):
        mock_check_output.side_effect = subprocess.SubprocessError("Subprocess error")
        result = update_localrepo_aur.run_cmd(["cmd"])
        self.assertEqual(result, "")
        mock_check_output.assert_called_once_with(["cmd"], text=True)

    @patch('update_localrepo_aur.subprocess.check_output')
    def test_run_cmd_os_error(self, mock_check_output):
        mock_check_output.side_effect = PermissionError("Permission denied")
        result = update_localrepo_aur.run_cmd(["cmd"])
        self.assertEqual(result, "")
        mock_check_output.assert_called_once_with(["cmd"], text=True)

    @patch('update_localrepo_aur.subprocess.run')
    def test_is_installed_true(self, mock_run):
        mock_run.return_value = MagicMock(stdout="pkg\notherpkg\n")
        self.assertTrue(update_localrepo_aur.is_installed("pkg"))
        mock_run.assert_called_once_with(["pacman", "-Qq"], capture_output=True, text=True, check=True)

    @patch('update_localrepo_aur.subprocess.run')
    def test_is_installed_false(self, mock_run):
        mock_run.return_value = MagicMock(stdout="otherpkg\n")
        self.assertFalse(update_localrepo_aur.is_installed("pkg"))
        mock_run.assert_called_once_with(["pacman", "-Qq"], capture_output=True, text=True, check=True)

    @patch('update_localrepo_aur.subprocess.run')
    def test_is_installed_caching(self, mock_run):
        # Set up a mock return value
        mock_run.return_value = MagicMock(stdout="pkg1\npkg2\n")

        # First call should populate the cache
        self.assertTrue(update_localrepo_aur.is_installed("pkg1"))
        mock_run.assert_called_once_with(["pacman", "-Qq"], capture_output=True, text=True, check=True)

        # Reset mock to verify it's NOT called again
        mock_run.reset_mock()

        # Second call should hit the cache
        self.assertTrue(update_localrepo_aur.is_installed("pkg2"))
        self.assertFalse(update_localrepo_aur.is_installed("pkg3"))

        # subprocess.run should NOT be called again
        mock_run.assert_not_called()

        # Check internal state explicitly
        self.assertEqual(update_localrepo_aur._installed_cache, {"pkg1", "pkg2"})

    @patch('update_localrepo_aur.subprocess.run')
    def test_is_installed_empty_cache_no_fallback(self, mock_run):
        # Edge case: Bulk pacman -Qq returns empty output (0 packages installed)
        mock_run.return_value = MagicMock(stdout="")
        self.assertFalse(update_localrepo_aur.is_installed("pkg1"))
        self.assertFalse(update_localrepo_aur.is_installed("pkg2"))
        # Must call pacman -Qq bulk query ONLY ONCE, without falling back to single query
        mock_run.assert_called_once_with(["pacman", "-Qq"], capture_output=True, text=True, check=True)

    @patch('update_localrepo_aur.subprocess.run')
    def test_is_installed_bulk_exception_fallback(self, mock_run):
        # Edge case: Bulk query raises exception, falls back to per-package query
        def run_side_effect(cmd, **kwargs):
            if cmd == ["pacman", "-Qq"]:
                raise subprocess.CalledProcessError(1, cmd)
            if cmd == ["pacman", "-Qq", "pkg1"]:
                return MagicMock(returncode=0)
            return MagicMock(returncode=1)

        mock_run.side_effect = run_side_effect
        self.assertTrue(update_localrepo_aur.is_installed("pkg1"))
        self.assertFalse(update_localrepo_aur.is_installed("pkg2"))

    @patch.object(update_localrepo_aur, 'repo_name', 'testrepo')
    @patch('update_localrepo_aur.run_cmd')
    def test_get_mkvpkg_packages_and_versions(self, mock_run_cmd):
        mock_run_cmd.return_value = "testrepo pkg1 1.0\ntestrepo pkg2 2.0\notherrepo pkg3 3.0"
        expected = {"pkg1": "1.0", "pkg2": "2.0"}
        self.assertEqual(update_localrepo_aur.get_mkvpkg_packages_and_versions(), expected)
        mock_run_cmd.assert_called_once_with(["pacman", "-Sl", "testrepo"])

    @patch.object(update_localrepo_aur, 'repo_name', '')
    @patch('update_localrepo_aur.run_cmd')
    def test_get_mkvpkg_packages_and_versions_empty(self, mock_run_cmd):
        self.assertEqual(update_localrepo_aur.get_mkvpkg_packages_and_versions(), {})
        mock_run_cmd.assert_not_called()

    @patch.object(update_localrepo_aur, 'repo_name', 'testrepo')
    @patch('update_localrepo_aur.run_cmd')
    def test_get_mkvpkg_packages_and_versions_empty_output(self, mock_run_cmd):
        mock_run_cmd.return_value = ""
        self.assertEqual(update_localrepo_aur.get_mkvpkg_packages_and_versions(), {})
        mock_run_cmd.assert_called_once_with(["pacman", "-Sl", "testrepo"])

    @patch.object(update_localrepo_aur, 'repo_name', 'testrepo')
    @patch('update_localrepo_aur.run_cmd')
    def test_get_mkvpkg_packages_and_versions_malformed_output(self, mock_run_cmd):
        # Line 1: Malformed (too few parts)
        # Line 2: Wrong repo
        # Line 3: Correct
        mock_run_cmd.return_value = "testrepo pkg1\notherrepo pkg2 2.0\ntestrepo pkg3 3.0"
        expected = {"pkg3": "3.0"}
        self.assertEqual(update_localrepo_aur.get_mkvpkg_packages_and_versions(), expected)
        mock_run_cmd.assert_called_once_with(["pacman", "-Sl", "testrepo"])

    @patch('update_localrepo_aur.subprocess.run')
    def test_is_installed_file_not_found(self, mock_run):
        mock_run.side_effect = FileNotFoundError("Command not found")
        self.assertFalse(update_localrepo_aur.is_installed("pkg"))

    @patch('update_localrepo_aur.urllib.request.urlopen')
    def test_query_aur_success(self, mock_urlopen):
        mock_response = MagicMock()
        mock_response.read.return_value = json.dumps({
            "results": [{"Name": "pkg1", "Version": "1.1"}]
        }).encode('utf-8')
        mock_urlopen.return_value.__enter__.return_value = mock_response

        expected = {"pkg1": "1.1"}
        self.assertEqual(update_localrepo_aur.query_aur(["pkg1"]), expected)

        # Verify request URL construction & timeout
        req = mock_urlopen.call_args[0][0]
        self.assertIn("https://aur.archlinux.org/rpc/?v=5&type=info", req.full_url)
        self.assertIn("arg%5B%5D=pkg1", req.full_url)
        self.assertEqual(mock_urlopen.call_args[1].get("timeout"), 10)

    @patch('update_localrepo_aur.urllib.request.urlopen')
    def test_query_aur_batching(self, mock_urlopen):
        mock_response = MagicMock()
        mock_response.read.return_value = json.dumps({"results": []}).encode('utf-8')
        mock_urlopen.return_value.__enter__.return_value = mock_response

        # Test batching over 50 packages (e.g. 75 packages = 2 requests)
        pkgs = [f"pkg{i}" for i in range(75)]
        update_localrepo_aur.query_aur(pkgs)
        self.assertEqual(mock_urlopen.call_count, 2)

    @patch('update_localrepo_aur.urllib.request.urlopen')
    def test_query_aur_failure(self, mock_urlopen):
        import urllib.error
        import http.client
        import json

        # URLError
        mock_urlopen.side_effect = urllib.error.URLError("Network error")
        with self.assertRaises(RuntimeError):
            update_localrepo_aur.query_aur(["pkg1"])

        # TimeoutError
        mock_urlopen.side_effect = TimeoutError("Request timed out")
        with self.assertRaises(RuntimeError):
            update_localrepo_aur.query_aur(["pkg1"])

        # HTTPException
        mock_urlopen.side_effect = http.client.IncompleteRead(b"")
        with self.assertRaises(RuntimeError):
            update_localrepo_aur.query_aur(["pkg1"])

        # UnicodeDecodeError / JSONDecodeError
        mock_resp = MagicMock()
        mock_resp.read.return_value = b"\xff\xfe\xfd"
        mock_urlopen.side_effect = None
        mock_urlopen.return_value.__enter__.return_value = mock_resp
        with self.assertRaises(RuntimeError):
            update_localrepo_aur.query_aur(["pkg1"])

        # JSONDecodeError
        mock_resp.read.return_value = b"invalid json{"
        with self.assertRaises(RuntimeError):
            update_localrepo_aur.query_aur(["pkg1"])

    @patch('update_localrepo_aur.urllib.request.urlopen')
    def test_query_aur_malformed_response_structure(self, mock_urlopen):
        mock_resp = MagicMock()
        # Test non-dict top level structure (e.g. list)
        mock_resp.read.return_value = json.dumps(["unexpected", "list"]).encode('utf-8')
        mock_urlopen.return_value.__enter__.return_value = mock_resp
        self.assertEqual(update_localrepo_aur.query_aur(["pkg1"]), {})

        # Test results containing non-dict elements or missing Name/Version keys
        mock_resp.read.return_value = json.dumps({
            "results": ["not_a_dict", {"Name": "pkg1"}, {"Version": "1.0"}]
        }).encode('utf-8')
        self.assertEqual(update_localrepo_aur.query_aur(["pkg1"]), {})

    def test_alpm_vercmp(self):
        # Test basic comparisons and edge cases ported from C rpmvercmp logic
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1.0", "1.0"), 0)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1.0a", "1.0"), -1)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1.0.a", "1.0"), 1)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1.0", "1.0.0"), -1)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("2.0-1", "1.0-2"), 1)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1:1.0", "2.0"), 1)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1.0_a", "1.0_b"), -1)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1.0", "1.0_a"), -1)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1.0a", "1.0a"), 0)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("0.99", "1.0"), -1)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1.0-1", "1.0-1"), 0)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1.0-2", "1.0-1"), 1)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1.0.0", "1.0.0"), 0)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("2.0.1", "2.0"), 1)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1.0alpha", "1.0"), -1)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1.0beta", "1.0alpha"), 1)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1.0rc1", "1.0beta"), 1)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1.0.1", "1.0rc1"), 1)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1.0+git", "1.0"), 1)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1.0-2", "1.0-2"), 0)

    def test_get_elevation_cmd(self):
        """Verify privilege elevation command selection for root and non-root callers."""
        with patch('os.geteuid', return_value=0):
            self.assertEqual(update_localrepo_aur.get_elevation_cmd(), [])
        with patch('os.geteuid', return_value=1000), \
                patch('shutil.which', side_effect=lambda t: '/usr/bin/sudo' if t == 'sudo' else None):
            self.assertEqual(update_localrepo_aur.get_elevation_cmd(), ["sudo"])
        with patch('os.geteuid', return_value=1000), \
                patch('shutil.which', side_effect=lambda t: '/usr/bin/doas' if t == 'doas' else None):
            self.assertEqual(update_localrepo_aur.get_elevation_cmd(), ["doas"])
        with patch('os.geteuid', return_value=1000), patch('shutil.which', return_value=None):
            self.assertIsNone(update_localrepo_aur.get_elevation_cmd())

    @patch('update_localrepo_aur.subprocess.run')
    @patch('update_localrepo_aur.query_aur')
    @patch('update_localrepo_aur.get_mkvpkg_packages_and_versions')
    @patch('update_localrepo_aur.alpm_vercmp')
    def test_main_batched_vercmp(
        self, mock_alpm_vercmp, mock_get_pkgs, mock_query_aur, mock_run
    ):
        """Verify batched vercmp removes only outdated packages and skips up-to-date ones."""
        mock_get_pkgs.return_value = {"pkg1": "1.0", "pkg2": "1.0"}
        mock_query_aur.return_value = {"pkg1": "2.0", "pkg2": "1.0-1"}
        # Mock alpm_vercmp output returning 1 for pkg1 (needs update) and 0 for pkg2 (same/older)
        mock_alpm_vercmp.side_effect = lambda a, b: 1 if a == "2.0" else 0
        mock_run.return_value = MagicMock(returncode=0)

        with patch.object(update_localrepo_aur, 'db_path', '/fake/db.tar.gz'), \
                patch.object(update_localrepo_aur, 'projects_dir', '/fake/projects'), \
                patch.object(update_localrepo_aur, 'repo_name', 'testrepo'), \
                patch('os.path.exists', return_value=True), \
                patch('os.path.isdir', return_value=False), \
                patch('update_localrepo_aur.is_installed', return_value=False), \
                patch('update_localrepo_aur.get_makepkg_gpgkey', return_value=''), \
                patch('update_localrepo_aur.get_elevation_cmd', return_value=['sudo']):
            update_localrepo_aur.main()

        # Verify alpm_vercmp was called
        mock_alpm_vercmp.assert_any_call("2.0", "1.0")
        mock_alpm_vercmp.assert_any_call("1.0-1", "1.0")
        # Verify repo-remove was called only for pkg1 and never for pkg2
        repo_remove_calls = [
            c for c in mock_run.call_args_list
            if c.args and isinstance(c.args[0], list) and c.args[0][0] == "repo-remove"
        ]
        self.assertEqual(len(repo_remove_calls), 1)
        self.assertEqual(
            repo_remove_calls[0].args[0],
            ["repo-remove", "-s", "-w", "--", "/fake/db.tar.gz", "pkg1"],
        )
        self.assertNotIn("pkg2", repo_remove_calls[0].args[0])

    @patch('update_localrepo_aur.subprocess.run')
    @patch('update_localrepo_aur.query_aur')
    @patch('update_localrepo_aur.get_mkvpkg_packages_and_versions')
    @patch('update_localrepo_aur.alpm_vercmp', return_value=1)
    def test_main_skips_pacman_sy_without_elevation(
        self, _mock_vercmp, mock_get_pkgs, mock_query_aur, mock_run
    ):
        """Verify pacman -Sy is not invoked unprivileged when no elevation tool is available."""
        mock_get_pkgs.return_value = {"pkg1": "1.0"}
        mock_query_aur.return_value = {"pkg1": "2.0"}
        mock_run.return_value = MagicMock(returncode=0)

        with patch.object(update_localrepo_aur, 'db_path', '/fake/db.tar.gz'), \
                patch.object(update_localrepo_aur, 'projects_dir', '/fake/projects'), \
                patch.object(update_localrepo_aur, 'repo_name', 'testrepo'), \
                patch('os.path.exists', return_value=True), \
                patch('os.path.isdir', return_value=False), \
                patch('update_localrepo_aur.is_installed', return_value=False), \
                patch('update_localrepo_aur.get_makepkg_gpgkey', return_value=''), \
                patch('update_localrepo_aur.get_elevation_cmd', return_value=None):
            update_localrepo_aur.main()

        pacman_sy_calls = [
            c for c in mock_run.call_args_list
            if c.args and isinstance(c.args[0], list) and "pacman" in c.args[0]
        ]
        self.assertEqual(pacman_sy_calls, [])

    @patch.object(update_localrepo_aur, 'db_path', '')
    def test_main_missing_env_vars(self):
        # Should return early
        self.assertIsNone(update_localrepo_aur.main())

    @patch.object(update_localrepo_aur, 'db_path', '/fake/db.tar.gz')
    @patch.object(update_localrepo_aur, 'projects_dir', '/fake/projects')
    @patch.object(update_localrepo_aur, 'repo_name', 'testrepo')
    @patch('os.path.exists', return_value=False)
    def test_main_db_not_exists(self, mock_exists):
        # Should return early
        self.assertIsNone(update_localrepo_aur.main())

    @patch.object(update_localrepo_aur, 'db_path', '/fake/db.tar.gz')
    @patch.object(update_localrepo_aur, 'projects_dir', '/fake/projects')
    @patch.object(update_localrepo_aur, 'repo_name', 'testrepo')
    @patch('os.path.exists', return_value=True)
    @patch('update_localrepo_aur.get_mkvpkg_packages_and_versions')
    def test_main_no_unmodified_pkgs(self, mock_get_pkgs, mock_exists):
        mock_get_pkgs.return_value = {}
        self.assertIsNone(update_localrepo_aur.main())

    @patch.object(update_localrepo_aur, 'db_path', '/fake/db.tar.gz')
    @patch.object(update_localrepo_aur, 'projects_dir', '/fake/projects')
    @patch.object(update_localrepo_aur, 'repo_name', 'testrepo')
    @patch('os.path.exists', return_value=True)
    @patch('os.path.isdir', return_value=False)
    @patch('update_localrepo_aur.get_mkvpkg_packages_and_versions')
    @patch('update_localrepo_aur.query_aur')
    @patch('update_localrepo_aur.is_installed')
    @patch('update_localrepo_aur.subprocess.run')
    @patch('update_localrepo_aur.get_makepkg_gpgkey', return_value='')
    @patch('update_localrepo_aur.alpm_vercmp')
    def test_main_priority_check_git(self, mock_alpm_vercmp, mock_gpg, mock_run, mock_is_installed, mock_query_aur, mock_get_pkgs, mock_isdir, mock_exists):
        mock_get_pkgs.return_value = {"pkg1": "1.0"}
        mock_query_aur.return_value = {"pkg1": "1.0"} # no update

        # is_installed will return True for "pkg1-git" to trigger priority check
        mock_is_installed.side_effect = lambda pkg: pkg == "pkg1-git"

        update_localrepo_aur.main()

        # pkg1 should be removed because pkg1-git is installed
        mock_run.assert_any_call(["repo-remove", "-s", "-w", "--", "/fake/db.tar.gz", "pkg1"], check=True)

    @patch('update_localrepo_aur.db_path', '/fake/db.tar.gz')
    @patch('update_localrepo_aur.projects_dir', '/fake/projects')
    @patch('update_localrepo_aur.repo_name', 'testrepo')
    @patch('os.path.exists', return_value=True)
    @patch('os.path.isdir', return_value=False)
    @patch('update_localrepo_aur.get_mkvpkg_packages_and_versions')
    @patch('update_localrepo_aur.query_aur')
    @patch('update_localrepo_aur.is_installed')
    @patch('update_localrepo_aur.subprocess.run')
    @patch('update_localrepo_aur.alpm_vercmp')
    @patch('update_localrepo_aur.get_makepkg_gpgkey', return_value='')
    def test_main_vercmp_valueerror_and_exception(self, mock_gpg, mock_alpm_vercmp, mock_run, mock_is_installed, mock_query_aur, mock_get_pkgs, mock_isdir, mock_exists):
        # test Exception in vercmp
        mock_get_pkgs.return_value = {"pkg1": "1.0", "pkg2": "1.0"}
        mock_query_aur.return_value = {"pkg1": "2.0", "pkg2": "2.0"}
        mock_is_installed.return_value = False

        # Initial comparison: pkg1 raises Exception, pkg2 returns 1
        # Re-validation comparison: pkg2 returns 1
        mock_alpm_vercmp.side_effect = [Exception("Comparison failed"), 1, 1]

        update_localrepo_aur.main()

        # pkg2 will have result=1, so repo-remove called for pkg2
        mock_run.assert_any_call(["repo-remove", "-s", "-w", "--", "/fake/db.tar.gz", "pkg2"], check=True)

    @patch('update_localrepo_aur.db_path', '/fake/db.tar.gz')
    @patch('update_localrepo_aur.projects_dir', '/fake/projects')
    @patch('update_localrepo_aur.repo_name', 'testrepo')
    @patch('os.path.exists', return_value=True)
    @patch('os.path.isdir', return_value=False)
    @patch('update_localrepo_aur.get_mkvpkg_packages_and_versions')
    @patch('update_localrepo_aur.query_aur')
    @patch('update_localrepo_aur.is_installed')
    @patch('update_localrepo_aur.subprocess.run')
    @patch('update_localrepo_aur.alpm_vercmp')
    @patch('update_localrepo_aur.get_makepkg_gpgkey', return_value='')
    def test_main_auto_update_installed_true(self, mock_gpg, mock_alpm_vercmp, mock_run, mock_is_installed, mock_query_aur, mock_get_pkgs, mock_isdir, mock_exists):
        update_localrepo_aur.auto_update_installed = True
        mock_get_pkgs.return_value = {"pkg1": "1.0"}
        mock_query_aur.return_value = {"pkg1": "2.0"}

        mock_is_installed.side_effect = lambda pkg: pkg == "pkg1"

        mock_alpm_vercmp.return_value = 1

        update_localrepo_aur.main()

        # pkg1 removed because auto_update_installed is True
        mock_run.assert_any_call(["repo-remove", "-s", "-w", "--", "/fake/db.tar.gz", "pkg1"], check=True)
        update_localrepo_aur.auto_update_installed = False # Reset

    @patch('update_localrepo_aur.db_path', '/fake/db.tar.gz')
    @patch('update_localrepo_aur.projects_dir', '/fake/projects')
    @patch('update_localrepo_aur.repo_name', 'testrepo')
    @patch('os.path.exists', return_value=True)
    @patch('os.path.isdir', return_value=False)
    @patch('update_localrepo_aur.get_mkvpkg_packages_and_versions')
    @patch('update_localrepo_aur.query_aur')
    @patch('update_localrepo_aur.is_installed')
    @patch('update_localrepo_aur.subprocess.run')
    @patch('update_localrepo_aur.alpm_vercmp')
    def test_main_auto_update_installed_false(self, mock_alpm_vercmp, mock_run, mock_is_installed, mock_query_aur, mock_get_pkgs, mock_isdir, mock_exists):
        update_localrepo_aur.auto_update_installed = False
        mock_get_pkgs.return_value = {"pkg1": "1.0"}
        mock_query_aur.return_value = {"pkg1": "2.0"}

        mock_is_installed.side_effect = lambda pkg: pkg == "pkg1"

        mock_alpm_vercmp.return_value = 1

        update_localrepo_aur.main()

        # We need to make sure repo-remove is NOT called
        for call in mock_run.call_args_list:
            self.assertNotEqual(call[0][0][0], "repo-remove")

    @patch('update_localrepo_aur.db_path', '/fake/db.tar.gz')
    @patch('update_localrepo_aur.projects_dir', '/fake/projects')
    @patch('update_localrepo_aur.repo_name', 'testrepo')
    @patch('os.path.exists', return_value=True)
    @patch('os.path.isdir', return_value=False)
    @patch('update_localrepo_aur.get_mkvpkg_packages_and_versions')
    @patch('update_localrepo_aur.query_aur')
    @patch('update_localrepo_aur.is_installed')
    @patch('update_localrepo_aur.subprocess.run')
    @patch('update_localrepo_aur.alpm_vercmp')
    def test_main_revalidate_version_prevents_stale_removal(self, mock_alpm_vercmp, mock_run, mock_is_installed, mock_query_aur, mock_get_pkgs, mock_isdir, mock_exists):
        # Initial scan returns 1.0, but re-validation scan returns 2.0 (new build added in background)
        mock_get_pkgs.side_effect = [{"pkg1": "1.0"}, {"pkg1": "2.0"}]
        mock_query_aur.return_value = {"pkg1": "2.0"}
        mock_is_installed.return_value = False

        # First comparison 2.0 vs 1.0 returns 1 (newer in AUR)
        # Re-validation comparison 2.0 vs 2.0 returns 0 (not newer)
        mock_alpm_vercmp.side_effect = [1, 0]

        update_localrepo_aur.main()

        # Should not call repo-remove because re-validation showed pkg1 is up-to-date
        for call in mock_run.call_args_list:
            if len(call[0]) > 0 and len(call[0][0]) > 0:
                self.assertNotEqual(call[0][0][0], "repo-remove")

    @patch.object(update_localrepo_aur, 'db_path', '/fake/db.tar.gz')
    @patch.object(update_localrepo_aur, 'projects_dir', '/fake/projects')
    @patch.object(update_localrepo_aur, 'repo_name', 'testrepo')
    @patch('os.path.exists', return_value=True)
    @patch('os.path.isdir', return_value=False)
    @patch('update_localrepo_aur.get_mkvpkg_packages_and_versions')
    @patch('update_localrepo_aur.query_aur')
    @patch('update_localrepo_aur.is_installed')
    @patch('update_localrepo_aur.subprocess.run')
    @patch('update_localrepo_aur.alpm_vercmp')
    @patch('update_localrepo_aur.get_makepkg_gpgkey', return_value='TESTKEY123')
    def test_main_subprocess_exceptions(self, mock_gpg, mock_alpm_vercmp, mock_run, mock_is_installed, mock_query_aur, mock_get_pkgs, mock_isdir, mock_exists):
        mock_get_pkgs.return_value = {"pkg1": "1.0"}
        mock_query_aur.return_value = {"pkg1": "2.0"}
        mock_is_installed.return_value = False

        mock_alpm_vercmp.return_value = 1

        def run_side_effect(args, **kwargs):
            if args[0] == "repo-remove":
                raise subprocess.CalledProcessError(1, ["repo-remove"])
            return MagicMock(returncode=0)

        mock_run.side_effect = run_side_effect

        # Should catch exception and print warning, but not crash
        update_localrepo_aur.main()

        # Ensure it was called with -s and -k <key>
        mock_run.assert_any_call(["repo-remove", "-s", "-k", "TESTKEY123", "-w", "--", "/fake/db.tar.gz", "pkg1"], check=True)

    @patch.object(update_localrepo_aur, 'db_path', '/fake/db.tar.gz')
    @patch.object(update_localrepo_aur, 'projects_dir', '/fake/projects')
    @patch.object(update_localrepo_aur, 'repo_name', 'testrepo')
    @patch('os.path.exists', return_value=True)
    @patch('os.path.isdir', return_value=False)
    @patch('update_localrepo_aur.get_mkvpkg_packages_and_versions')
    @patch('update_localrepo_aur.query_aur')
    @patch('update_localrepo_aur.is_installed')
    @patch('update_localrepo_aur.subprocess.run')
    @patch('update_localrepo_aur.alpm_vercmp')
    def test_main_subprocess_exceptions_sudo(self, mock_alpm_vercmp, mock_run, mock_is_installed, mock_query_aur, mock_get_pkgs, mock_isdir, mock_exists):
        mock_get_pkgs.return_value = {"pkg1": "1.0"}
        mock_query_aur.return_value = {"pkg1": "2.0"}
        mock_is_installed.return_value = False

        mock_alpm_vercmp.return_value = 1

        def run_side_effect(args, **kwargs):
            if args[0] in ("sudo", "pacman"):
                raise FileNotFoundError("command not found")
            return MagicMock(returncode=0)

        mock_run.side_effect = run_side_effect

        # Should catch exception and print warning, but not crash
        update_localrepo_aur.main()

    @patch.object(update_localrepo_aur, 'db_path', '/fake/db.tar.gz')
    @patch.object(update_localrepo_aur, 'projects_dir', '/fake/projects')
    @patch.object(update_localrepo_aur, 'repo_name', 'testrepo')
    @patch('os.path.exists', return_value=True)
    @patch('os.path.isdir', return_value=False)
    @patch('update_localrepo_aur.get_mkvpkg_packages_and_versions')
    @patch('update_localrepo_aur.query_aur')
    @patch('update_localrepo_aur.is_installed')
    @patch('update_localrepo_aur.subprocess.run')
    @patch('update_localrepo_aur.alpm_vercmp')
    def test_main_continue_when_aur_or_local_missing(self, mock_alpm_vercmp, mock_run, mock_is_installed, mock_query_aur, mock_get_pkgs, mock_isdir, mock_exists):
        # We test lines 139 (continue) where aur_ver or local_ver are None or match
        mock_get_pkgs.return_value = {"pkg1": "1.0", "pkg2": "2.0"}
        mock_query_aur.return_value = {"pkg1": "1.0"} # no update for pkg1
        mock_is_installed.return_value = False

        # We shouldn't even call check_output
        mock_alpm_vercmp.return_value = 0

        update_localrepo_aur.main()

        mock_alpm_vercmp.assert_not_called()
        for call in mock_run.call_args_list:
            self.assertNotEqual(call[0][0][0], "repo-remove")

    @patch.object(update_localrepo_aur, 'db_path', '/fake/db.tar.gz')
    @patch.object(update_localrepo_aur, 'projects_dir', '/fake/projects')
    @patch.object(update_localrepo_aur, 'repo_name', 'testrepo')
    @patch('os.path.exists', return_value=True)
    @patch('os.path.isdir', return_value=False)
    @patch('update_localrepo_aur.ensure_repo_lock_clear', return_value=False)
    @patch('update_localrepo_aur.get_mkvpkg_packages_and_versions')
    @patch('update_localrepo_aur.query_aur')
    @patch('update_localrepo_aur.is_installed')
    @patch('update_localrepo_aur.subprocess.run')
    @patch('update_localrepo_aur.alpm_vercmp')
    def test_main_skips_repo_remove_when_lock_active(
        self, mock_alpm_vercmp, mock_run, mock_is_installed, mock_query_aur,
        mock_get_pkgs, mock_ensure_lock, mock_isdir, mock_exists
    ):
        mock_get_pkgs.return_value = {"pkg1": "1.0"}
        mock_query_aur.return_value = {"pkg1": "2.0"}
        mock_is_installed.return_value = False
        mock_alpm_vercmp.return_value = 1

        update_localrepo_aur.main()

        mock_ensure_lock.assert_called_once_with("/fake/db.tar.gz")
        mock_run.assert_not_called()

    @patch.object(update_localrepo_aur, 'db_path', '/fake/LOCALREPO.db.tar.gz')
    @patch.object(update_localrepo_aur, 'projects_dir', '/fake/projects')
    @patch.object(update_localrepo_aur, 'repo_name', 'testrepo')
    @patch('os.path.exists', return_value=True)
    @patch('os.path.isdir', return_value=False)
    @patch('update_localrepo_aur.ensure_repo_signatures', return_value=False)
    @patch('update_localrepo_aur.ensure_repo_lock_clear', return_value=True)
    @patch('update_localrepo_aur.get_makepkg_gpgkey', return_value='TESTKEY123')
    @patch('update_localrepo_aur.get_mkvpkg_packages_and_versions')
    @patch('update_localrepo_aur.query_aur')
    @patch('update_localrepo_aur.is_installed')
    @patch('update_localrepo_aur.subprocess.run')
    @patch('update_localrepo_aur.alpm_vercmp')
    def test_main_skips_pacman_sy_when_signature_verification_fails(
        self, mock_alpm_vercmp, mock_run, mock_is_installed, mock_query_aur,
        mock_get_pkgs, mock_gpg, mock_ensure_lock, mock_ensure_sigs, mock_isdir, mock_exists
    ):
        mock_get_pkgs.return_value = {"pkg1": "1.0"}
        mock_query_aur.return_value = {"pkg1": "2.0"}
        mock_is_installed.return_value = False
        mock_alpm_vercmp.return_value = 1
        mock_run.return_value = MagicMock(returncode=0)

        update_localrepo_aur.main()

        mock_ensure_sigs.assert_called_once_with("/fake/LOCALREPO.db.tar.gz", "TESTKEY123")
        for call in mock_run.call_args_list:
            self.assertNotEqual(call[0][0], ["sudo", "pacman", "-Sy"])


class TestRepoSignatureVerification(unittest.TestCase):

    @patch('update_localrepo_aur.subprocess.run')
    def test_ensure_repo_signatures_passes_when_valid(self, mock_run):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "LOCALREPO.db.tar.gz")
            files_path = os.path.join(tmpdir, "LOCALREPO.files.tar.gz")
            for p in (db_path, f"{db_path}.sig", files_path, f"{files_path}.sig"):
                with open(p, "wb") as f:
                    f.write(b"data")

            mock_run.return_value = MagicMock(returncode=0)
            self.assertTrue(update_localrepo_aur.ensure_repo_signatures(db_path, "TESTKEY123"))
            self.assertEqual(mock_run.call_count, 2)
            mock_run.assert_any_call(
                ["gpg", "--verify", f"{db_path}.sig", db_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            mock_run.assert_any_call(
                ["gpg", "--verify", f"{files_path}.sig", files_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

    @patch('update_localrepo_aur.subprocess.run')
    def test_ensure_repo_signatures_resigns_stale_hardlinked_sig(self, mock_run):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "LOCALREPO.db.tar.gz")
            files_path = os.path.join(tmpdir, "LOCALREPO.files.tar.gz")
            db_old_sig = f"{db_path}.old.sig"
            files_old_sig = f"{files_path}.old.sig"
            db_sig = f"{db_path}.sig"
            files_sig = f"{files_path}.sig"

            for p in (db_path, files_path):
                with open(p, "wb") as f:
                    f.write(b"new-db-bytes")
            for p in (db_old_sig, files_old_sig):
                with open(p, "wb") as f:
                    f.write(b"old-sig-bytes")
            # Simulate repo-remove rotate_db hardlink when signing failed
            os.link(db_old_sig, db_sig)
            os.link(files_old_sig, files_sig)
            os.symlink("LOCALREPO.db.tar.gz", os.path.join(tmpdir, "LOCALREPO.db"))
            os.symlink("LOCALREPO.files.tar.gz", os.path.join(tmpdir, "LOCALREPO.files"))

            resigned = set()

            def run_side_effect(cmd, **kwargs):
                if cmd[:2] == ["gpg", "--verify"]:
                    sig_arg = cmd[2]
                    return MagicMock(returncode=0 if sig_arg in resigned else 1)
                if cmd[:2] == ["gpg", "--batch"]:
                    out_idx = cmd.index("-o") + 1
                    out_sig = cmd[out_idx]
                    with open(out_sig, "wb") as f:
                        f.write(b"fresh-sig-bytes")
                    resigned.add(out_sig)
                    return MagicMock(returncode=0)
                return MagicMock(returncode=0)

            mock_run.side_effect = run_side_effect

            self.assertTrue(update_localrepo_aur.ensure_repo_signatures(db_path, "TESTKEY123"))

            with open(db_old_sig, "rb") as f:
                self.assertEqual(f.read(), b"old-sig-bytes")
            with open(files_old_sig, "rb") as f:
                self.assertEqual(f.read(), b"old-sig-bytes")
            with open(db_sig, "rb") as f:
                self.assertEqual(f.read(), b"fresh-sig-bytes")
            with open(files_sig, "rb") as f:
                self.assertEqual(f.read(), b"fresh-sig-bytes")
            self.assertEqual(os.readlink(os.path.join(tmpdir, "LOCALREPO.db.sig")), "LOCALREPO.db.tar.gz.sig")
            self.assertEqual(os.readlink(os.path.join(tmpdir, "LOCALREPO.files.sig")), "LOCALREPO.files.tar.gz.sig")
            mock_run.assert_any_call(
                [
                    "gpg", "--batch", "--yes", "--detach-sign", "--use-agent", "--no-armor",
                    "-u", "TESTKEY123", "-o", db_sig, db_path,
                ],
                check=True,
            )

    @patch('update_localrepo_aur.subprocess.run')
    def test_ensure_repo_signatures_returns_false_on_sign_failure(self, mock_run):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "LOCALREPO.db.tar.gz")
            with open(db_path, "wb") as f:
                f.write(b"data")

            mock_run.side_effect = subprocess.CalledProcessError(2, ["gpg"])
            self.assertFalse(update_localrepo_aur.ensure_repo_signatures(db_path, "TESTKEY123"))


class TestRepoLockfileHandling(unittest.TestCase):

    def test_no_lockfile_returns_true(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = f"{tmpdir}/LOCALREPO.db.tar.gz"
            self.assertTrue(update_localrepo_aur.ensure_repo_lock_clear(db_path, timeout=1))

    def test_removes_stale_dead_pid_lockfile(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = f"{tmpdir}/LOCALREPO.db.tar.gz"
            lockfile = f"{db_path}.lck"
            with open(lockfile, "w", encoding="utf-8") as f:
                f.write("99999999\n")
            with patch('os.path.isdir', return_value=False):
                self.assertTrue(update_localrepo_aur.ensure_repo_lock_clear(db_path, timeout=1))
            self.assertFalse(os.path.exists(lockfile))

    def test_removes_recycled_non_repo_pid_lockfile(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = f"{tmpdir}/LOCALREPO.db.tar.gz"
            lockfile = f"{db_path}.lck"
            # Current python test runner PID is alive, but is not repo-add/repo-remove
            with open(lockfile, "w", encoding="utf-8") as f:
                f.write(f"{os.getpid()}\n")
            self.assertTrue(update_localrepo_aur.ensure_repo_lock_clear(db_path, timeout=1))
            self.assertFalse(os.path.exists(lockfile))

    def test_removes_corrupt_and_old_empty_lockfiles(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = f"{tmpdir}/LOCALREPO.db.tar.gz"
            lockfile = f"{db_path}.lck"

            with open(lockfile, "w", encoding="utf-8") as f:
                f.write("not-a-pid\n")
            self.assertTrue(update_localrepo_aur.ensure_repo_lock_clear(db_path, timeout=1))
            self.assertFalse(os.path.exists(lockfile))

            with open(lockfile, "w", encoding="utf-8") as f:
                pass
            old_ts = 1000000.0
            os.utime(lockfile, (old_ts, old_ts))
            self.assertTrue(update_localrepo_aur.ensure_repo_lock_clear(db_path, timeout=1))
            self.assertFalse(os.path.exists(lockfile))

    def test_preserves_live_repo_tool_lockfile_and_times_out(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = f"{tmpdir}/LOCALREPO.db.tar.gz"
            lockfile = f"{db_path}.lck"
            with open(lockfile, "w", encoding="utf-8") as f:
                f.write("424242\n")
            with patch('update_localrepo_aur.is_live_repo_tool_pid', return_value=True):
                self.assertFalse(update_localrepo_aur.ensure_repo_lock_clear(db_path, timeout=0))
            self.assertTrue(os.path.exists(lockfile))


class TestVercmpPurePython(unittest.TestCase):

    def test_rpmvercmp(self):
        # Basic numeric comparisons
        self.assertEqual(update_localrepo_aur.rpmvercmp("1.0", "1.0"), 0)
        self.assertLess(update_localrepo_aur.rpmvercmp("1.0", "1.1"), 0)
        self.assertGreater(update_localrepo_aur.rpmvercmp("1.1", "1.0"), 0)
        self.assertGreater(update_localrepo_aur.rpmvercmp("1.10", "1.2"), 0)

        # Alphanumeric comparisons
        self.assertGreater(update_localrepo_aur.rpmvercmp("1.0", "1.0a"), 0)
        self.assertLess(update_localrepo_aur.rpmvercmp("1.0a", "1.0b"), 0)
        self.assertGreater(update_localrepo_aur.rpmvercmp("1.1", "1.a"), 0)
        self.assertLess(update_localrepo_aur.rpmvercmp("alpha", "beta"), 0)

        # Zero padding
        self.assertEqual(update_localrepo_aur.rpmvercmp("001", "1"), 0)
        self.assertEqual(update_localrepo_aur.rpmvercmp("1.01", "1.1"), 0)

        # Empty string and edge cases
        self.assertEqual(update_localrepo_aur.rpmvercmp("", ""), 0)
        self.assertLess(update_localrepo_aur.rpmvercmp("", "1"), 0)
        self.assertGreater(update_localrepo_aur.rpmvercmp("1", ""), 0)

    def test_parse_evr(self):
        self.assertEqual(update_localrepo_aur.parse_evr("1.0"), ("0", "1.0", None))
        self.assertEqual(update_localrepo_aur.parse_evr("1.0-1"), ("0", "1.0", "1"))
        self.assertEqual(update_localrepo_aur.parse_evr("2:1.0-3"), ("2", "1.0", "3"))
        self.assertEqual(update_localrepo_aur.parse_evr("10:2.0.1-0.1"), ("10", "2.0.1", "0.1"))
        self.assertEqual(update_localrepo_aur.parse_evr("1.0-alpha-1"), ("0", "1.0-alpha", "1"))

        # Edge cases
        self.assertEqual(update_localrepo_aur.parse_evr(""), ("0", "", None))
        self.assertEqual(update_localrepo_aur.parse_evr(":"), ("0", "", None))
        self.assertEqual(update_localrepo_aur.parse_evr(":1.0"), ("0", "1.0", None))
        self.assertEqual(update_localrepo_aur.parse_evr("1:"), ("1", "", None))
        self.assertEqual(update_localrepo_aur.parse_evr("1:1.0"), ("1", "1.0", None))
        self.assertEqual(update_localrepo_aur.parse_evr("-1"), ("0", "", "1"))
        self.assertEqual(update_localrepo_aur.parse_evr("1:1.0-2-3"), ("1", "1.0-2", "3"))
        self.assertEqual(update_localrepo_aur.parse_evr("1:1.0-"), ("1", "1.0", ""))
        self.assertEqual(update_localrepo_aur.parse_evr("1:-"), ("1", "", ""))
        self.assertEqual(update_localrepo_aur.parse_evr("1.0-"), ("0", "1.0", ""))

    def test_alpm_vercmp_edge_cases(self):
        # Equal versions
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1.0", "1.0"), 0)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1.0-1", "1.0-1"), 0)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1:1.0", "1:1.0"), 0)

        # Epoch priority
        self.assertGreater(update_localrepo_aur.alpm_vercmp("1:1.0", "0:2.0"), 0)
        self.assertLess(update_localrepo_aur.alpm_vercmp("1:1.0", "2:0.9"), 0)

        # Release version comparison
        self.assertLess(update_localrepo_aur.alpm_vercmp("1.0-1", "1.0-2"), 0)
        self.assertGreater(update_localrepo_aur.alpm_vercmp("1.0-10", "1.0-2"), 0)

        # Standard version ordering
        self.assertLess(update_localrepo_aur.alpm_vercmp("1.0", "1.0.1"), 0)
        self.assertGreater(update_localrepo_aur.alpm_vercmp("1.0.1", "1.0"), 0)
        self.assertLess(update_localrepo_aur.alpm_vercmp("1.0.a", "1.0.b"), 0)
        self.assertLess(update_localrepo_aur.alpm_vercmp("1.0a", "1.0"), 0)
        self.assertEqual(update_localrepo_aur.alpm_vercmp("1.01", "1.1"), 0)

        # None / Empty edge cases
        self.assertEqual(update_localrepo_aur.alpm_vercmp("", ""), 0)
        self.assertLess(update_localrepo_aur.alpm_vercmp("", "1.0"), 0)
        self.assertGreater(update_localrepo_aur.alpm_vercmp("1.0", ""), 0)


class TestPkgbuildChecksums(unittest.TestCase):
    def test_pkgbuild_and_srcinfo_checksums(self):
        """Regression test ensuring PKGBUILD and .SRCINFO sha256sums match actual files."""
        import os
        repo_dir = os.path.dirname(os.path.abspath(__file__))
        pkgbuild_path = os.path.join(repo_dir, "PKGBUILD")

        if not os.path.exists(pkgbuild_path):
            self.skipTest("PKGBUILD not found")

        with open(pkgbuild_path, "r", encoding="utf-8") as f:
            pkgbuild_content = f.read()

        import re
        source_match = re.search(r'source=\((.*?)\)', pkgbuild_content, re.DOTALL)
        self.assertIsNotNone(source_match, "source array missing from PKGBUILD")
        sources = [s.strip(' "$\'\t') for s in source_match.group(1).splitlines() if s.strip()]

        sums_match = re.search(r'sha256sums=\((.*?)\)', pkgbuild_content, re.DOTALL)
        self.assertIsNotNone(sums_match, "sha256sums array missing from PKGBUILD")
        declared_sums = [s.strip(' "$\'\t') for s in sums_match.group(1).splitlines() if s.strip()]

        import hashlib
        for src, declared_sum in zip(sources, declared_sums):
            if declared_sum.upper() == 'SKIP':
                continue
            src_path = os.path.join(repo_dir, src)
            self.assertTrue(os.path.exists(src_path), f"Source file {src} referenced in PKGBUILD does not exist")
            with open(src_path, "rb") as f:
                actual_sum = hashlib.sha256(f.read()).hexdigest()
            self.assertEqual(actual_sum, declared_sum, f"SHA256 checksum mismatch for {src}")


if __name__ == '__main__':
    unittest.main()


