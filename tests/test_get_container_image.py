"""Tests for get_container_image() function."""

import pytest
from pathlib import Path

import clink


class TestGetContainerImage:
    """Tests for get_container_image() function."""

    def test_image_flag_highest_priority(self, mock_args, temp_work_dir, clink_script_basic):
        """The -i flag should take highest priority."""
        args = mock_args(image='docker.io/custom:v1', label='k8s')
        image = clink.get_container_image(args, temp_work_dir)
        assert image == 'docker.io/custom:v1'

    def test_positional_label_second_priority(self, mock_args, temp_work_dir, clink_script_with_exports):
        """Positional label should override .clink.sh tag."""
        # clink_script_with_exports has 'k8s' tag
        args = mock_args(label='hugo')
        image = clink.get_container_image(args, temp_work_dir)
        assert image == f'{clink.DEFAULT_REGISTRY}:hugo'

    def test_clink_script_tag_third_priority(self, mock_args, temp_work_dir, clink_script_with_exports):
        """Tag from .clink.sh should be used if no label or image specified."""
        args = mock_args()
        image = clink.get_container_image(args, temp_work_dir)
        assert image == f'{clink.DEFAULT_REGISTRY}:k8s'

    def test_default_to_latest_fallback(self, mock_args, temp_work_dir):
        """Should default to 'latest' when no other source available."""
        args = mock_args()
        image = clink.get_container_image(args, temp_work_dir)
        assert image == f'{clink.DEFAULT_REGISTRY}:latest'

    def test_script_without_tag_uses_default(self, mock_args, temp_work_dir, clink_script_no_tag):
        """Script without tag should fall back to default."""
        args = mock_args()
        image = clink.get_container_image(args, temp_work_dir)
        assert image == f'{clink.DEFAULT_REGISTRY}:latest'

    def test_image_flag_with_full_url(self, mock_args, temp_work_dir):
        """Full image URL should be passed through unchanged."""
        args = mock_args(image='ghcr.io/myorg/myimage:v2.0.0')
        image = clink.get_container_image(args, temp_work_dir)
        assert image == 'ghcr.io/myorg/myimage:v2.0.0'

    def test_label_builds_registry_url(self, mock_args, temp_work_dir):
        """Label should be combined with default registry."""
        args = mock_args(label='custom-tag')
        image = clink.get_container_image(args, temp_work_dir)
        assert image == f'{clink.DEFAULT_REGISTRY}:custom-tag'
