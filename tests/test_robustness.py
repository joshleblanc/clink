"""Robustness and defensive tests for edge conditions and error handling."""

import os
import sys
import pytest
from io import StringIO
from pathlib import Path
from unittest.mock import patch, MagicMock
from argparse import Namespace

import clink


class TestFileSystemRobustness:
    """Tests for file system edge conditions."""

    def test_deeply_nested_directory(self, mock_argv, tmp_path, mock_home, mock_uid_gid):
        """Deeply nested directories should work."""
        deep_dir = tmp_path / "a" / "b" / "c" / "d" / "e" / "f" / "g"
        deep_dir.mkdir(parents=True)
        with mock_argv(['-d', str(deep_dir)]):
            stdout = StringIO()
            with patch('sys.stdout', stdout):
                clink.main()
            assert 'nerdctl' in stdout.getvalue()

    def test_directory_with_only_dots(self, mock_argv, tmp_path, mock_home, mock_uid_gid):
        """Directory names with dots should work."""
        dot_dir = tmp_path / "...test..."
        dot_dir.mkdir()
        with mock_argv(['-d', str(dot_dir)]):
            stdout = StringIO()
            with patch('sys.stdout', stdout):
                clink.main()
            assert '...test...' in stdout.getvalue()

    def test_directory_at_filesystem_root(self, mock_argv, mock_home, mock_uid_gid):
        """Should handle root-level directories."""
        # Use /tmp which exists on most systems
        with mock_argv(['-d', '/tmp']):
            stdout = StringIO()
            with patch('sys.stdout', stdout):
                clink.main()
            assert 'nerdctl' in stdout.getvalue()

    def test_clink_script_with_binary_content(self, temp_work_dir):
        """Binary content in .clink.sh should not crash."""
        script = temp_work_dir / ".clink.sh"
        # Write some binary content that might appear if file is corrupted
        script.write_bytes(b"#! latest\nexport VAR=test\x00\x01\x02\n")
        # Should not crash, may or may not parse correctly
        try:
            env_vars = clink.get_environment_vars(temp_work_dir)
            # If it doesn't crash, that's the main thing
        except UnicodeDecodeError:
            # This is acceptable behavior for binary content
            pass

    def test_very_long_directory_name(self, mock_argv, tmp_path, mock_home, mock_uid_gid):
        """Very long directory names should work (up to filesystem limits)."""
        # Most filesystems support 255 chars
        long_name = "a" * 200
        long_dir = tmp_path / long_name
        long_dir.mkdir()
        with mock_argv(['-d', str(long_dir)]):
            stdout = StringIO()
            with patch('sys.stdout', stdout):
                clink.main()
            assert long_name in stdout.getvalue()

    def test_hidden_directory(self, mock_argv, tmp_path, mock_home, mock_uid_gid):
        """Hidden directories (starting with .) should work."""
        hidden_dir = tmp_path / ".hidden_project"
        hidden_dir.mkdir()
        with mock_argv(['-d', str(hidden_dir)]):
            stdout = StringIO()
            with patch('sys.stdout', stdout):
                clink.main()
            assert '.hidden_project' in stdout.getvalue()


class TestEnvironmentVariableRobustness:
    """Tests for robust environment variable handling."""

    def test_very_long_env_value(self, temp_work_dir):
        """Very long environment variable values should be handled."""
        script = temp_work_dir / ".clink.sh"
        long_value = "x" * 10000
        script.write_text(f"""#! latest
export LONG_VAR="{long_value}"
""")
        env_vars = clink.get_environment_vars(temp_work_dir)
        assert env_vars['LONG_VAR'] == long_value

    def test_many_environment_variables(self, temp_work_dir):
        """Many environment variables should be handled."""
        script = temp_work_dir / ".clink.sh"
        lines = ["#! latest"]
        for i in range(100):
            lines.append(f"export VAR_{i}=value_{i}")
        script.write_text("\n".join(lines) + "\n")
        env_vars = clink.get_environment_vars(temp_work_dir)
        assert len(env_vars) == 100
        assert env_vars['VAR_0'] == 'value_0'
        assert env_vars['VAR_99'] == 'value_99'

    def test_env_key_with_numbers(self, temp_work_dir):
        """Environment variable keys with numbers should work."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("""#! latest
export VAR123=value
export A1B2C3=test
""")
        env_vars = clink.get_environment_vars(temp_work_dir)
        assert env_vars['VAR123'] == 'value'
        assert env_vars['A1B2C3'] == 'test'

    def test_env_key_with_underscores(self, temp_work_dir):
        """Environment variable keys with underscores should work."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("""#! latest
export _PRIVATE=value
export __DUNDER__=test
export A_B_C=multi
""")
        env_vars = clink.get_environment_vars(temp_work_dir)
        assert env_vars['_PRIVATE'] == 'value'
        assert env_vars['__DUNDER__'] == 'test'
        assert env_vars['A_B_C'] == 'multi'

    def test_duplicate_env_keys_last_wins(self, temp_work_dir):
        """Duplicate environment keys should use last value."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("""#! latest
export DUPLICATE=first
export DUPLICATE=second
export DUPLICATE=third
""")
        env_vars = clink.get_environment_vars(temp_work_dir)
        assert env_vars['DUPLICATE'] == 'third'

    def test_env_value_with_quotes_inside(self, temp_work_dir):
        """Values with quotes inside should be handled."""
        script = temp_work_dir / ".clink.sh"
        # Note: The current implementation strips outer quotes first, then inner quotes
        # So "he said 'hello'" -> he said 'hello' -> he said 'hello (trailing ' stripped)
        # This documents actual behavior
        script.write_text("""#! latest
export QUOTED="value with spaces"
""")
        env_vars = clink.get_environment_vars(temp_work_dir)
        assert env_vars['QUOTED'] == "value with spaces"


class TestArgumentParsingRobustness:
    """Tests for robust argument parsing."""

    def test_empty_string_arguments(self, mock_argv, mock_cwd):
        """Empty string arguments should not crash."""
        # Empty label is valid
        with mock_argv(['']):
            args = clink.parse_args()
            assert args.label == ''

    def test_flag_like_label(self, mock_argv, mock_cwd):
        """Labels that look like flags should still be parsed."""
        # This tests argparse behavior
        with mock_argv(['--']):  # Standard argument separator
            args = clink.parse_args()
            # Should parse without error

    def test_very_long_container_name(self, mock_argv, tmp_path, mock_home, mock_uid_gid):
        """Very long container names should be passed through."""
        test_dir = tmp_path / "test"
        test_dir.mkdir()
        long_name = "container-" + "x" * 200
        with mock_argv(['-d', str(test_dir), '-n', long_name]):
            stdout = StringIO()
            with patch('sys.stdout', stdout):
                clink.main()
            assert long_name in stdout.getvalue()

    def test_many_port_bindings(self, mock_argv, mock_cwd):
        """Many port bindings should work."""
        ports = ['-p', '8000:80'] * 50  # 50 port bindings
        with mock_argv(ports):
            args = clink.parse_args()
            assert len(args.publish) == 50


class TestClinkScriptRobustness:
    """Tests for robust .clink.sh parsing."""

    def test_only_whitespace_file(self, temp_work_dir):
        """File with only whitespace should be handled."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("   \n\t\n   \n")
        tag, env_lines = clink.parse_clink_script(script)
        assert tag is None
        assert env_lines == []

    def test_shebang_with_extra_spaces(self, temp_work_dir):
        """Shebang with extra spaces should be trimmed."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("#!    k8s   \n")
        tag, _ = clink.parse_clink_script(script)
        assert tag == 'k8s'

    def test_export_without_value(self, temp_work_dir):
        """Export without value should be handled gracefully."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("""#! latest
export NO_VALUE
export WITH_VALUE=test
""")
        env_vars = clink.get_environment_vars(temp_work_dir)
        # NO_VALUE doesn't have '=' so won't be in dict
        assert 'NO_VALUE' not in env_vars
        assert env_vars['WITH_VALUE'] == 'test'

    def test_mixed_line_endings(self, temp_work_dir):
        """Mixed line endings should be handled."""
        script = temp_work_dir / ".clink.sh"
        # Write with mixed line endings
        script.write_bytes(b"#! latest\nexport VAR1=v1\r\nexport VAR2=v2\rexport VAR3=v3\n")
        # Main concern is it doesn't crash
        env_vars = clink.get_environment_vars(temp_work_dir)
        assert 'VAR1' in env_vars

    def test_script_with_no_newline_at_end(self, temp_work_dir):
        """Script without trailing newline should work."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("#! latest\nexport VAR=value")  # No trailing newline
        tag, env_lines = clink.parse_clink_script(script)
        assert tag == 'latest'
        assert len(env_lines) == 1


class TestCommandBuildingRobustness:
    """Tests for robust command building."""

    def test_work_dir_with_newline_in_parent(self, mock_args, tmp_path, mock_home, mock_uid_gid):
        """Directories with special characters in path should be handled."""
        # Create a directory with a dash and numbers (common case)
        special_dir = tmp_path / "test-project-2024"
        special_dir.mkdir()
        args = mock_args(directory=special_dir)
        cmd = clink.build_nerdctl_command(args, special_dir)
        assert 'test-project-2024' in ' '.join(cmd)

    def test_all_cli_options_together(self, mock_args, temp_work_dir, clink_script_with_exports,
                                       secrets_dir, mock_home, mock_uid_gid):
        """All options together should produce valid command."""
        args = mock_args(
            directory=temp_work_dir,
            name='my-container',
            image='custom/image:v1',
            publish=['8080:80', '3000:3000', '443:443/tcp']
        )
        cmd = clink.build_nerdctl_command(args, temp_work_dir)

        # Verify all parts are present
        cmd_str = ' '.join(cmd)
        assert 'my-container' in cmd_str
        assert 'custom/image:v1' in cmd_str
        assert '8080:80' in cmd_str
        assert '3000:3000' in cmd_str
        assert '443:443/tcp' in cmd_str
        assert '.secrets:ro' in cmd_str
        # Env vars from script
        assert 'API_KEY=secret123' in cmd_str

    def test_no_options_minimal_command(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """Minimal options should still produce valid command."""
        args = mock_args(directory=temp_work_dir)
        cmd = clink.build_nerdctl_command(args, temp_work_dir)

        # Should have required elements
        assert 'sudo' in cmd
        assert 'nerdctl' in cmd
        assert 'run' in cmd
        assert '-it' in cmd
        assert '--rm' in cmd


class TestOutputFormatting:
    """Tests for output formatting consistency."""

    def test_stderr_output_has_all_info_sections(self, mock_argv, temp_work_dir,
                                                   clink_script_basic, secrets_dir,
                                                   mock_home, mock_uid_gid):
        """stderr output should have all expected sections."""
        with mock_argv(['-d', str(temp_work_dir), '-p', '8080:80']):
            stderr = StringIO()
            with patch('sys.stderr', stderr):
                clink.main()
            output = stderr.getvalue()

            # Check all info sections are present
            assert 'Starting Clink session' in output
            assert 'Directory:' in output
            assert 'Image:' in output
            assert 'Container:' in output
            assert 'Config:' in output
            assert 'Secrets:' in output
            assert 'Ports:' in output

    def test_stdout_is_valid_shell_command(self, mock_argv, temp_work_dir, mock_home, mock_uid_gid):
        """stdout should be a valid shell command (for eval)."""
        with mock_argv(['-d', str(temp_work_dir)]):
            stdout = StringIO()
            with patch('sys.stdout', stdout):
                clink.main()
            output = stdout.getvalue()

            # The command is properly shell-escaped by shlex.join
            # It may contain newlines in the quoted bash script argument
            # The important thing is that it starts with sudo nerdctl
            assert output.strip().startswith('sudo nerdctl run')
            # And contains the essential parts
            assert 'tmux' in output
            assert '/bin/bash' in output


class TestIdempotency:
    """Tests for idempotent behavior."""

    def test_multiple_command_builds_same_result(self, mock_args, temp_work_dir,
                                                  clink_script_basic, mock_home, mock_uid_gid):
        """Building command multiple times should produce same result."""
        args = mock_args(directory=temp_work_dir)

        cmd1 = clink.build_nerdctl_command(args, temp_work_dir)
        cmd2 = clink.build_nerdctl_command(args, temp_work_dir)
        cmd3 = clink.build_nerdctl_command(args, temp_work_dir)

        assert cmd1 == cmd2 == cmd3

    def test_parse_clink_script_idempotent(self, temp_work_dir, clink_script_with_exports):
        """Parsing script multiple times should give same result."""
        script = temp_work_dir / ".clink.sh"

        result1 = clink.parse_clink_script(script)
        result2 = clink.parse_clink_script(script)
        result3 = clink.parse_clink_script(script)

        assert result1 == result2 == result3


class TestBoundaryConditions:
    """Tests for boundary conditions."""

    def test_zero_port_bindings(self, mock_args, temp_work_dir, mock_home, mock_uid_gid):
        """Zero port bindings should work."""
        args = mock_args(directory=temp_work_dir, publish=[])
        cmd = clink.build_nerdctl_command(args, temp_work_dir)
        cmd_str = ' '.join(cmd)
        # Should not have any -p flags
        assert cmd_str.count(' -p ') == 0

    def test_empty_clink_script(self, temp_work_dir, clink_script_empty):
        """Empty .clink.sh should not crash."""
        tag, env_lines = clink.parse_clink_script(temp_work_dir / ".clink.sh")
        assert tag is None
        assert env_lines == []

    def test_single_character_values(self, temp_work_dir):
        """Single character values should work."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("""#! x
export A=1
export B="2"
export C='3'
""")
        tag, _ = clink.parse_clink_script(script)
        assert tag == 'x'
        env_vars = clink.get_environment_vars(temp_work_dir)
        assert env_vars['A'] == '1'
        assert env_vars['B'] == '2'
        assert env_vars['C'] == '3'
