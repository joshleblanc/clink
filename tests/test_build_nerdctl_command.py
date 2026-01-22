"""Tests for build_nerdctl_command() function."""

import os
import pytest
from pathlib import Path
from unittest.mock import patch

import clink


class TestBuildNerdctlCommand:
    """Tests for build_nerdctl_command() function."""

    def test_basic_command_structure(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """Command should have basic structure: sudo nerdctl run -it --rm."""
        args = mock_args(directory=temp_work_dir)
        cmd = clink.build_nerdctl_command(args, temp_work_dir)
        assert cmd[0:3] == ['sudo', 'nerdctl', 'run']
        assert '-it' in cmd
        assert '--rm' in cmd

    def test_default_container_name(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """Default container name should be clink-<dirname>."""
        args = mock_args(directory=temp_work_dir)
        cmd = clink.build_nerdctl_command(args, temp_work_dir)
        name_idx = cmd.index('--name')
        assert cmd[name_idx + 1] == f'clink-{temp_work_dir.name}'

    def test_custom_container_name(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """Custom container name via -n should be used."""
        args = mock_args(directory=temp_work_dir, name='my-custom-container')
        cmd = clink.build_nerdctl_command(args, temp_work_dir)
        name_idx = cmd.index('--name')
        assert cmd[name_idx + 1] == 'my-custom-container'

    def test_user_uid_gid(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """User should be set to UID:GID."""
        args = mock_args(directory=temp_work_dir)
        cmd = clink.build_nerdctl_command(args, temp_work_dir)
        user_idx = cmd.index('--user')
        assert cmd[user_idx + 1] == '1000:1000'

    def test_home_env_set(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """HOME environment variable should be set to /home/clink."""
        args = mock_args(directory=temp_work_dir)
        cmd = clink.build_nerdctl_command(args, temp_work_dir)
        # Find -e HOME=/home/clink
        for i, item in enumerate(cmd):
            if item == '-e' and i + 1 < len(cmd) and cmd[i + 1] == 'HOME=/home/clink':
                return  # Found it
        pytest.fail("HOME=/home/clink not found in command")

    def test_work_directory_mount(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """Work directory should be mounted."""
        args = mock_args(directory=temp_work_dir)
        cmd = clink.build_nerdctl_command(args, temp_work_dir)
        work_dir_str = str(temp_work_dir.absolute())
        expected_mount = f'{work_dir_str}:{work_dir_str}'
        assert expected_mount in ' '.join(cmd)

    def test_claude_json_mount(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """~/.claude.json should be mounted."""
        args = mock_args(directory=temp_work_dir)
        cmd = clink.build_nerdctl_command(args, temp_work_dir)
        # Check that .claude.json is mounted
        cmd_str = ' '.join(cmd)
        assert '.claude.json:/home/clink/.claude.json' in cmd_str

    def test_claude_json_created_if_missing(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """~/.claude.json should be created if missing."""
        args = mock_args(directory=temp_work_dir)
        clink.build_nerdctl_command(args, temp_work_dir)
        assert (mock_home / '.claude.json').exists()

    def test_claude_dir_mount(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """~/.claude/ directory should be mounted."""
        args = mock_args(directory=temp_work_dir)
        cmd = clink.build_nerdctl_command(args, temp_work_dir)
        cmd_str = ' '.join(cmd)
        assert '.claude:/home/clink/.claude' in cmd_str

    def test_claude_dir_created_with_permissions(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """~/.claude/ directory should be created with 0o700 permissions."""
        args = mock_args(directory=temp_work_dir)
        clink.build_nerdctl_command(args, temp_work_dir)
        claude_dir = mock_home / '.claude'
        assert claude_dir.exists()
        assert claude_dir.is_dir()
        # Check permissions (stat returns mode including file type bits)
        assert (claude_dir.stat().st_mode & 0o777) == 0o700

    def test_secrets_mount_when_exists(self, mock_args, temp_work_dir, secrets_dir, mock_home, mock_uid_gid):
        """Secrets directory should be mounted read-only when exists."""
        args = mock_args(directory=temp_work_dir)
        cmd = clink.build_nerdctl_command(args, temp_work_dir)
        cmd_str = ' '.join(cmd)
        work_dir_str = str(temp_work_dir.absolute())
        assert f'{secrets_dir.absolute()}:{work_dir_str}/.secrets:ro' in cmd_str

    def test_secrets_not_mounted_when_missing(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """Secrets directory should not be mounted when missing."""
        args = mock_args(directory=temp_work_dir)
        cmd = clink.build_nerdctl_command(args, temp_work_dir)
        cmd_str = ' '.join(cmd)
        assert '.secrets:ro' not in cmd_str

    def test_port_bindings(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """Port bindings from -p should be added."""
        args = mock_args(directory=temp_work_dir, publish=['8080:80', '3000:3000'])
        cmd = clink.build_nerdctl_command(args, temp_work_dir)
        # Find -p flags
        port_flags = []
        for i, item in enumerate(cmd):
            if item == '-p' and i + 1 < len(cmd):
                port_flags.append(cmd[i + 1])
        assert '8080:80' in port_flags
        assert '3000:3000' in port_flags

    def test_environment_variables_from_script(self, mock_args, temp_work_dir, clink_script_with_exports, mock_home, mock_uid_gid):
        """Environment variables from script should be added."""
        args = mock_args(directory=temp_work_dir)
        cmd = clink.build_nerdctl_command(args, temp_work_dir)
        cmd_str = ' '.join(cmd)
        assert 'API_KEY=secret123' in cmd_str
        assert 'DEBUG=true' in cmd_str

    def test_image_in_command(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """Image should be in the command."""
        args = mock_args(directory=temp_work_dir, image='my-custom-image:v1')
        cmd = clink.build_nerdctl_command(args, temp_work_dir)
        assert 'my-custom-image:v1' in cmd

    def test_entry_script_with_tmux(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """Entry script should contain tmux setup."""
        args = mock_args(directory=temp_work_dir)
        cmd = clink.build_nerdctl_command(args, temp_work_dir)
        # Last args should be /bin/bash -c <script>
        assert cmd[-3] == '/bin/bash'
        assert cmd[-2] == '-c'
        entry_script = cmd[-1]
        assert 'tmux new-session' in entry_script
        assert 'claude' in entry_script
        assert 'clink' in entry_script

    def test_entry_script_sources_clink_sh(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """Entry script should source .clink.sh if it exists."""
        args = mock_args(directory=temp_work_dir)
        cmd = clink.build_nerdctl_command(args, temp_work_dir)
        entry_script = cmd[-1]
        work_dir_str = str(temp_work_dir.absolute())
        assert f". '{work_dir_str}/.clink.sh'" in entry_script

    def test_existing_claude_files_not_recreated(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """Existing claude files should not be recreated."""
        # Pre-create the files
        claude_json = mock_home / '.claude.json'
        claude_dir = mock_home / '.claude'
        claude_json.write_text('{"existing": true}')
        claude_dir.mkdir(mode=0o755)

        args = mock_args(directory=temp_work_dir)
        clink.build_nerdctl_command(args, temp_work_dir)

        # Check files still have original content/permissions
        assert claude_json.read_text() == '{"existing": true}'
        assert (claude_dir.stat().st_mode & 0o777) == 0o755  # Original permissions

    def test_working_directory_flag(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """Working directory should be set with -w flag."""
        args = mock_args(directory=temp_work_dir)
        cmd = clink.build_nerdctl_command(args, temp_work_dir)
        w_idx = cmd.index('-w')
        assert cmd[w_idx + 1] == str(temp_work_dir.absolute())

    def test_persistent_home_mount(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """Persistent home directory should be mounted at /home/clink."""
        args = mock_args(directory=temp_work_dir)
        cmd = clink.build_nerdctl_command(args, temp_work_dir)
        cmd_str = ' '.join(cmd)
        expected_path = mock_home / '.local' / 'share' / 'clink' / temp_work_dir.name
        assert f'{expected_path}:/home/clink' in cmd_str

    def test_persistent_home_created_if_missing(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """Persistent home directory should be created if missing."""
        args = mock_args(directory=temp_work_dir)
        expected_path = mock_home / '.local' / 'share' / 'clink' / temp_work_dir.name
        assert not expected_path.exists()
        clink.build_nerdctl_command(args, temp_work_dir)
        assert expected_path.exists()
        assert expected_path.is_dir()
        assert (expected_path.stat().st_mode & 0o777) == 0o755

    def test_persistent_home_not_recreated_if_exists(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """Existing persistent home directory should not be recreated."""
        expected_path = mock_home / '.local' / 'share' / 'clink' / temp_work_dir.name
        expected_path.mkdir(parents=True, mode=0o700)
        marker_file = expected_path / 'marker.txt'
        marker_file.write_text('existing')

        args = mock_args(directory=temp_work_dir)
        clink.build_nerdctl_command(args, temp_work_dir)

        assert marker_file.exists()
        assert marker_file.read_text() == 'existing'
        # Permissions should be unchanged
        assert (expected_path.stat().st_mode & 0o777) == 0o700
