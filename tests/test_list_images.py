"""Tests for list_images() function."""

import sys
import pytest
from io import StringIO
from unittest.mock import patch

import clink


class TestListImages:
    """Tests for list_images() function."""

    def test_all_output_to_stderr(self):
        """All output should go to stderr."""
        stdout = StringIO()
        stderr = StringIO()
        with patch('sys.stdout', stdout), patch('sys.stderr', stderr):
            clink.list_images()
        assert stdout.getvalue() == ""
        assert stderr.getvalue() != ""

    def test_all_images_listed(self):
        """All available images should be listed."""
        stderr = StringIO()
        with patch('sys.stderr', stderr):
            clink.list_images()
        output = stderr.getvalue()
        for label in clink.AVAILABLE_IMAGES:
            assert label in output

    def test_registry_shown(self):
        """Registry URL should be shown."""
        stderr = StringIO()
        with patch('sys.stderr', stderr):
            clink.list_images()
        output = stderr.getvalue()
        assert clink.DEFAULT_REGISTRY in output

    def test_descriptions_shown(self):
        """Descriptions for images should be shown."""
        stderr = StringIO()
        with patch('sys.stderr', stderr):
            clink.list_images()
        output = stderr.getvalue()
        for desc in clink.AVAILABLE_IMAGES.values():
            assert desc in output

    def test_header_shown(self):
        """Header should be present in output."""
        stderr = StringIO()
        with patch('sys.stderr', stderr):
            clink.list_images()
        output = stderr.getvalue()
        assert "Available Clink container images" in output
