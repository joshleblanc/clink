"""Tests for parse_args() and StderrVersionAction."""

import sys
import pytest
from pathlib import Path
from unittest.mock import patch
from io import StringIO

import clink


class TestStderrVersionAction:
    """Tests for StderrVersionAction class."""

    def test_version_prints_to_stderr(self, mock_argv):
        """Version flag should print to stderr, not stdout."""
        with mock_argv(['--version']):
            stderr = StringIO()
            with patch('sys.stderr', stderr):
                with pytest.raises(SystemExit) as exc_info:
                    clink.parse_args()
            assert exc_info.value.code == 0
            assert "clink 1.0.0" in stderr.getvalue()

    def test_version_short_flag(self, mock_argv):
        """Short -v flag should also print version to stderr."""
        with mock_argv(['-v']):
            stderr = StringIO()
            with patch('sys.stderr', stderr):
                with pytest.raises(SystemExit) as exc_info:
                    clink.parse_args()
            assert exc_info.value.code == 0
            assert "clink 1.0.0" in stderr.getvalue()


class TestParseArgs:
    """Tests for parse_args() function."""

    def test_no_arguments_uses_cwd(self, mock_argv, mock_cwd, temp_work_dir):
        """No arguments should use current working directory."""
        with mock_argv([]):
            args = clink.parse_args()
        assert args.directory == temp_work_dir
        assert args.label is None
        assert args.image is None

    def test_positional_label_only(self, mock_argv, mock_cwd, temp_work_dir):
        """Positional label argument should set label."""
        with mock_argv(['k8s']):
            args = clink.parse_args()
        assert args.label == 'k8s'
        assert args.directory == temp_work_dir

    def test_positional_label_and_path(self, mock_argv, tmp_path):
        """Positional label and path should both be set."""
        test_dir = tmp_path / "myproject"
        test_dir.mkdir()
        with mock_argv(['hugo', str(test_dir)]):
            args = clink.parse_args()
        assert args.label == 'hugo'
        assert args.directory == test_dir

    def test_directory_flag(self, mock_argv, tmp_path):
        """The -d/--directory flag should set directory."""
        test_dir = tmp_path / "project"
        test_dir.mkdir()
        with mock_argv(['-d', str(test_dir)]):
            args = clink.parse_args()
        assert args.directory == test_dir

    def test_directory_long_flag(self, mock_argv, tmp_path):
        """The --directory flag should set directory."""
        test_dir = tmp_path / "project"
        test_dir.mkdir()
        with mock_argv(['--directory', str(test_dir)]):
            args = clink.parse_args()
        assert args.directory == test_dir

    def test_positional_path_overrides_directory_flag(self, mock_argv, tmp_path):
        """Positional path should override -d flag."""
        dir1 = tmp_path / "dir1"
        dir2 = tmp_path / "dir2"
        dir1.mkdir()
        dir2.mkdir()
        with mock_argv(['-d', str(dir1), 'latest', str(dir2)]):
            args = clink.parse_args()
        assert args.directory == dir2

    def test_image_flag(self, mock_argv, mock_cwd):
        """The -i/--image flag should set custom image."""
        with mock_argv(['-i', 'docker.io/myimage:v1']):
            args = clink.parse_args()
        assert args.image == 'docker.io/myimage:v1'

    def test_image_long_flag(self, mock_argv, mock_cwd):
        """The --image flag should set custom image."""
        with mock_argv(['--image', 'docker.io/myimage:v1']):
            args = clink.parse_args()
        assert args.image == 'docker.io/myimage:v1'

    def test_name_flag(self, mock_argv, mock_cwd):
        """The -n/--name flag should set container name."""
        with mock_argv(['-n', 'my-container']):
            args = clink.parse_args()
        assert args.name == 'my-container'

    def test_name_long_flag(self, mock_argv, mock_cwd):
        """The --name flag should set container name."""
        with mock_argv(['--name', 'my-container']):
            args = clink.parse_args()
        assert args.name == 'my-container'

    def test_publish_single_port(self, mock_argv, mock_cwd):
        """Single -p flag should add one port binding."""
        with mock_argv(['-p', '8080:80']):
            args = clink.parse_args()
        assert args.publish == ['8080:80']

    def test_publish_multiple_ports(self, mock_argv, mock_cwd):
        """Multiple -p flags should add multiple port bindings."""
        with mock_argv(['-p', '8080:80', '-p', '3000:3000', '-p', '443:443']):
            args = clink.parse_args()
        assert args.publish == ['8080:80', '3000:3000', '443:443']

    def test_list_images_flag(self, mock_argv, mock_cwd):
        """The --list-images flag should be set."""
        with mock_argv(['--list-images']):
            args = clink.parse_args()
        assert args.list_images is True

    def test_combined_flags(self, mock_argv, tmp_path):
        """Multiple flags can be combined."""
        test_dir = tmp_path / "project"
        test_dir.mkdir()
        with mock_argv([
            '-n', 'mycontainer',
            '-p', '8080:80',
            '-p', '3000:3000',
            '-d', str(test_dir),
            'k8s'
        ]):
            args = clink.parse_args()
        assert args.name == 'mycontainer'
        assert args.publish == ['8080:80', '3000:3000']
        assert args.label == 'k8s'
        assert args.directory == test_dir
