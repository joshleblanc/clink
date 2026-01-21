"""Shared fixtures for Clink test suite."""

import os
import pytest
from pathlib import Path
from unittest.mock import patch


@pytest.fixture
def temp_dir(tmp_path):
    """Provide a temporary directory for testing."""
    return tmp_path


@pytest.fixture
def temp_work_dir(tmp_path):
    """Provide a simulated project directory."""
    work_dir = tmp_path / "test_project"
    work_dir.mkdir()
    return work_dir


@pytest.fixture
def clink_script_basic(temp_work_dir):
    """Create a .clink.sh with just a tag."""
    script = temp_work_dir / ".clink.sh"
    script.write_text("#! latest\n")
    return script


@pytest.fixture
def clink_script_with_exports(temp_work_dir):
    """Create a .clink.sh with tag and exports."""
    script = temp_work_dir / ".clink.sh"
    script.write_text("""#! k8s
# This is a comment
export API_KEY="secret123"
export DEBUG=true
export QUOTED='single_quoted'
""")
    return script


@pytest.fixture
def clink_script_no_tag(temp_work_dir):
    """Create a .clink.sh without shebang tag."""
    script = temp_work_dir / ".clink.sh"
    script.write_text("""# No tag here
export SOME_VAR=value
""")
    return script


@pytest.fixture
def clink_script_empty(temp_work_dir):
    """Create an empty .clink.sh."""
    script = temp_work_dir / ".clink.sh"
    script.write_text("")
    return script


@pytest.fixture
def secrets_dir(temp_work_dir):
    """Create a .secrets directory with test file."""
    secrets = temp_work_dir / ".secrets"
    secrets.mkdir()
    (secrets / "test_secret.txt").write_text("secret content")
    return secrets


@pytest.fixture
def mock_home(tmp_path):
    """Mock Path.home() to return a temp directory."""
    home_dir = tmp_path / "home"
    home_dir.mkdir()
    with patch.object(Path, 'home', return_value=home_dir):
        yield home_dir


@pytest.fixture
def mock_uid_gid():
    """Mock os.getuid() and os.getgid() to return 1000."""
    with patch('os.getuid', return_value=1000), \
         patch('os.getgid', return_value=1000):
        yield


@pytest.fixture
def mock_cwd(temp_work_dir):
    """Mock Path.cwd() to return temp work directory."""
    with patch.object(Path, 'cwd', return_value=temp_work_dir):
        yield temp_work_dir


@pytest.fixture
def mock_argv():
    """Helper to mock sys.argv for argument parsing."""
    def _mock_argv(args):
        return patch('sys.argv', ['clink'] + args)
    return _mock_argv


@pytest.fixture
def mock_args():
    """Create a mock args namespace."""
    from argparse import Namespace
    def _mock_args(**kwargs):
        defaults = {
            'label': None,
            'path': None,
            'directory': None,
            'image': None,
            'name': None,
            'publish': [],
            'list_images': False,
        }
        defaults.update(kwargs)
        return Namespace(**defaults)
    return _mock_args
