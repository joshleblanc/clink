"""Tests for get_environment_vars() function."""

import pytest
from pathlib import Path

import clink


class TestGetEnvironmentVars:
    """Tests for get_environment_vars() function."""

    def test_no_script_returns_empty_dict(self, temp_work_dir):
        """Missing script should return empty dict."""
        env_vars = clink.get_environment_vars(temp_work_dir)
        assert env_vars == {}

    def test_script_with_no_exports(self, temp_work_dir):
        """Script without exports should return empty dict."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("""#! latest
# Just comments
""")
        env_vars = clink.get_environment_vars(temp_work_dir)
        assert env_vars == {}

    def test_script_with_exports(self, clink_script_with_exports, temp_work_dir):
        """Script with exports should return dict with values."""
        env_vars = clink.get_environment_vars(temp_work_dir)
        assert 'API_KEY' in env_vars
        assert env_vars['API_KEY'] == 'secret123'
        assert 'DEBUG' in env_vars
        assert env_vars['DEBUG'] == 'true'

    def test_double_quoted_values(self, temp_work_dir):
        """Double-quoted values should have quotes stripped."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("""#! latest
export MY_VAR="quoted value"
""")
        env_vars = clink.get_environment_vars(temp_work_dir)
        assert env_vars['MY_VAR'] == 'quoted value'

    def test_single_quoted_values(self, temp_work_dir):
        """Single-quoted values should have quotes stripped."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("""#! latest
export MY_VAR='single quoted'
""")
        env_vars = clink.get_environment_vars(temp_work_dir)
        assert env_vars['MY_VAR'] == 'single quoted'

    def test_unquoted_values(self, temp_work_dir):
        """Unquoted values should be captured as-is."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("""#! latest
export MY_VAR=unquoted_value
""")
        env_vars = clink.get_environment_vars(temp_work_dir)
        assert env_vars['MY_VAR'] == 'unquoted_value'

    def test_value_with_equals_sign(self, temp_work_dir):
        """Values containing equals sign should be handled correctly."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("""#! latest
export CONNECTION_STRING="host=localhost;port=5432"
""")
        env_vars = clink.get_environment_vars(temp_work_dir)
        assert env_vars['CONNECTION_STRING'] == 'host=localhost;port=5432'

    def test_empty_value(self, temp_work_dir):
        """Empty values should be captured as empty string."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("""#! latest
export EMPTY_VAR=
""")
        env_vars = clink.get_environment_vars(temp_work_dir)
        assert env_vars['EMPTY_VAR'] == ''

    def test_whitespace_around_key(self, temp_work_dir):
        """Whitespace around key should be trimmed."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("""#! latest
export  SPACED_KEY = value
""")
        env_vars = clink.get_environment_vars(temp_work_dir)
        # Note: The key has spaces stripped, value will have leading space
        assert 'SPACED_KEY' in env_vars

    def test_multiple_exports(self, temp_work_dir):
        """Multiple exports should all be captured."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("""#! latest
export VAR1=value1
export VAR2="value2"
export VAR3='value3'
export VAR4=value4
""")
        env_vars = clink.get_environment_vars(temp_work_dir)
        assert len(env_vars) == 4
        assert env_vars['VAR1'] == 'value1'
        assert env_vars['VAR2'] == 'value2'
        assert env_vars['VAR3'] == 'value3'
        assert env_vars['VAR4'] == 'value4'
