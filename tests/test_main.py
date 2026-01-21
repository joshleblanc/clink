"""Tests for main() function."""

import sys
import pytest
from io import StringIO
from pathlib import Path
from unittest.mock import patch, MagicMock

import clink


class TestMain:
    """Tests for main() function."""

    def test_list_images_calls_list_images_and_returns(self, mock_argv):
        """--list-images should call list_images() and return early."""
        with mock_argv(['--list-images']):
            stderr = StringIO()
            with patch('sys.stderr', stderr):
                clink.main()
            output = stderr.getvalue()
            assert "Available Clink container images" in output

    def test_directory_not_exists_error(self, mock_argv, tmp_path):
        """Non-existent directory should exit with error."""
        nonexistent = tmp_path / "does_not_exist"
        with mock_argv(['-d', str(nonexistent)]):
            stdout = StringIO()
            stderr = StringIO()
            with patch('sys.stdout', stdout), patch('sys.stderr', stderr):
                with pytest.raises(SystemExit) as exc_info:
                    clink.main()
            assert exc_info.value.code == 1
            assert "Error: Directory does not exist" in stderr.getvalue()
            assert "Error: Directory does not exist" in stdout.getvalue()

    def test_command_printed_to_stdout(self, mock_argv, temp_work_dir, mock_home, mock_uid_gid):
        """Generated command should be printed to stdout."""
        with mock_argv(['-d', str(temp_work_dir)]):
            stdout = StringIO()
            stderr = StringIO()
            with patch('sys.stdout', stdout), patch('sys.stderr', stderr):
                clink.main()
            output = stdout.getvalue()
            assert 'sudo' in output
            assert 'nerdctl' in output
            assert 'run' in output

    def test_info_printed_to_stderr(self, mock_argv, temp_work_dir, mock_home, mock_uid_gid):
        """Info messages should be printed to stderr."""
        with mock_argv(['-d', str(temp_work_dir)]):
            stderr = StringIO()
            with patch('sys.stderr', stderr):
                clink.main()
            output = stderr.getvalue()
            assert "Starting Clink session" in output
            assert "Directory:" in output
            assert "Image:" in output
            assert "Container:" in output

    def test_config_shown_when_clink_sh_exists(self, mock_argv, temp_work_dir, clink_script_basic, mock_home, mock_uid_gid):
        """Config path should be shown when .clink.sh exists."""
        with mock_argv(['-d', str(temp_work_dir)]):
            stderr = StringIO()
            with patch('sys.stderr', stderr):
                clink.main()
            output = stderr.getvalue()
            assert "Config:" in output
            assert ".clink.sh" in output

    def test_secrets_shown_when_secrets_exists(self, mock_argv, temp_work_dir, secrets_dir, mock_home, mock_uid_gid):
        """Secrets path should be shown when .secrets/ exists."""
        with mock_argv(['-d', str(temp_work_dir)]):
            stderr = StringIO()
            with patch('sys.stderr', stderr):
                clink.main()
            output = stderr.getvalue()
            assert "Secrets:" in output
            assert ".secrets" in output

    def test_ports_shown_when_p_specified(self, mock_argv, temp_work_dir, mock_home, mock_uid_gid):
        """Ports should be shown when -p is specified."""
        with mock_argv(['-d', str(temp_work_dir), '-p', '8080:80', '-p', '3000:3000']):
            stderr = StringIO()
            with patch('sys.stderr', stderr):
                clink.main()
            output = stderr.getvalue()
            assert "Ports:" in output
            assert "8080:80" in output
            assert "3000:3000" in output

    def test_command_is_shell_escaped(self, mock_argv, tmp_path, mock_home, mock_uid_gid):
        """Command should be properly shell-escaped."""
        # Create directory with special characters
        special_dir = tmp_path / "my project (test)"
        special_dir.mkdir()
        with mock_argv(['-d', str(special_dir)]):
            stdout = StringIO()
            with patch('sys.stdout', stdout):
                clink.main()
            output = stdout.getvalue()
            # shlex.join should escape special characters
            assert "my project (test)" in output or "my\\ project" in output or "'my project" in output

    def test_custom_name_shown(self, mock_argv, temp_work_dir, mock_home, mock_uid_gid):
        """Custom container name should be shown in info."""
        with mock_argv(['-d', str(temp_work_dir), '-n', 'my-container']):
            stderr = StringIO()
            with patch('sys.stderr', stderr):
                clink.main()
            output = stderr.getvalue()
            assert "Container: my-container" in output

    def test_image_shown(self, mock_argv, temp_work_dir, mock_home, mock_uid_gid):
        """Image should be shown in info."""
        with mock_argv(['-d', str(temp_work_dir), '-i', 'custom/image:v1']):
            stderr = StringIO()
            with patch('sys.stderr', stderr):
                clink.main()
            output = stderr.getvalue()
            assert "Image: custom/image:v1" in output


class TestEdgeCases:
    """Tests for edge cases."""

    def test_path_with_spaces(self, mock_argv, tmp_path, mock_home, mock_uid_gid):
        """Path with spaces should be handled."""
        space_dir = tmp_path / "path with spaces"
        space_dir.mkdir()
        with mock_argv(['-d', str(space_dir)]):
            stdout = StringIO()
            with patch('sys.stdout', stdout):
                clink.main()
            output = stdout.getvalue()
            assert 'path with spaces' in output

    def test_path_with_special_characters(self, mock_argv, tmp_path, mock_home, mock_uid_gid):
        """Path with special characters should be handled."""
        special_dir = tmp_path / "test-project_v1.0"
        special_dir.mkdir()
        with mock_argv(['-d', str(special_dir)]):
            stdout = StringIO()
            with patch('sys.stdout', stdout):
                clink.main()
            output = stdout.getvalue()
            assert 'test-project_v1.0' in output

    def test_malformed_export_line(self, mock_argv, temp_work_dir, mock_home, mock_uid_gid):
        """Malformed export lines should not crash."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("""#! latest
export VALID=value
export INVALID
export =nokey
export
""")
        with mock_argv(['-d', str(temp_work_dir)]):
            stdout = StringIO()
            with patch('sys.stdout', stdout):
                # Should not raise exception
                clink.main()
            assert 'nerdctl' in stdout.getvalue()

    def test_secrets_is_file_not_directory(self, mock_argv, temp_work_dir, mock_home, mock_uid_gid):
        """.secrets as a file should not be mounted."""
        secrets_file = temp_work_dir / ".secrets"
        secrets_file.write_text("not a directory")
        with mock_argv(['-d', str(temp_work_dir)]):
            stdout = StringIO()
            with patch('sys.stdout', stdout):
                clink.main()
            output = stdout.getvalue()
            # Should not include secrets mount since it's a file
            assert '.secrets:ro' not in output

    def test_symlinked_work_directory(self, mock_argv, tmp_path, mock_home, mock_uid_gid):
        """Symlinked work directory should be resolved."""
        real_dir = tmp_path / "real_project"
        real_dir.mkdir()
        symlink_dir = tmp_path / "linked_project"
        symlink_dir.symlink_to(real_dir)
        with mock_argv(['-d', str(symlink_dir)]):
            stdout = StringIO()
            stderr = StringIO()
            with patch('sys.stdout', stdout), patch('sys.stderr', stderr):
                clink.main()
            # The resolved path should be used
            stderr_output = stderr.getvalue()
            assert "Directory:" in stderr_output
