"""Tests for parse_clink_script() function."""

import pytest
from pathlib import Path

import clink


class TestParsClinkScript:
    """Tests for parse_clink_script() function."""

    def test_nonexistent_script_returns_none(self, temp_work_dir):
        """Nonexistent script should return (None, [])."""
        script_path = temp_work_dir / ".clink.sh"
        tag, env_vars = clink.parse_clink_script(script_path)
        assert tag is None
        assert env_vars == []

    def test_script_with_tag_only(self, clink_script_basic, temp_work_dir):
        """Script with only tag should return tag and empty list."""
        tag, env_vars = clink.parse_clink_script(clink_script_basic)
        assert tag == "latest"
        assert env_vars == []

    def test_script_with_tag_and_exports(self, clink_script_with_exports, temp_work_dir):
        """Script with tag and exports should return both."""
        tag, env_vars = clink.parse_clink_script(clink_script_with_exports)
        assert tag == "k8s"
        assert len(env_vars) == 3
        assert 'export API_KEY="secret123"' in env_vars
        assert 'export DEBUG=true' in env_vars
        assert "export QUOTED='single_quoted'" in env_vars

    def test_script_without_tag(self, clink_script_no_tag, temp_work_dir):
        """Script without shebang tag should return None for tag."""
        tag, env_vars = clink.parse_clink_script(clink_script_no_tag)
        assert tag is None
        assert len(env_vars) == 1
        assert 'export SOME_VAR=value' in env_vars

    def test_empty_file(self, clink_script_empty, temp_work_dir):
        """Empty file should return (None, [])."""
        tag, env_vars = clink.parse_clink_script(clink_script_empty)
        assert tag is None
        assert env_vars == []

    def test_whitespace_handling_in_tag(self, temp_work_dir):
        """Tag with extra whitespace should be trimmed."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("#!   k8s   \n")
        tag, env_vars = clink.parse_clink_script(script)
        assert tag == "k8s"

    def test_comments_not_captured(self, temp_work_dir):
        """Regular comments should not be captured."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("""#! latest
# This is a comment
# Another comment
export VAR=value
# Comment after export
""")
        tag, env_vars = clink.parse_clink_script(script)
        assert tag == "latest"
        assert len(env_vars) == 1
        assert 'export VAR=value' in env_vars

    def test_export_with_various_whitespace(self, temp_work_dir):
        """Export lines with various whitespace should be handled."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("""#! latest
export VAR1=value1
   export VAR2=value2
export VAR3="value with spaces"
""")
        tag, env_vars = clink.parse_clink_script(script)
        assert tag == "latest"
        # Note: lines are stripped, so indented export should be captured
        assert len(env_vars) == 3

    def test_shebang_on_non_first_line_not_captured(self, temp_work_dir):
        """Shebang on non-first line should not be captured as tag."""
        script = temp_work_dir / ".clink.sh"
        script.write_text("""# comment first
#! k8s
export VAR=value
""")
        tag, env_vars = clink.parse_clink_script(script)
        assert tag is None  # First line is comment, not shebang
        assert len(env_vars) == 1
