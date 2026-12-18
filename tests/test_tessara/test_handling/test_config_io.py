"""
test_tessara.test_handling.test_config_io
=========================================

Tests for the configuration loading utilities.

See Also
--------
tessara.handling.config_io
"""

from pathlib import Path

import pytest

from tessara.handling.config_io import load_yaml


@pytest.mark.parametrize("prefer_omegaconf", [True, False])
def test_load_yaml_reads_a_mapping(tmp_path: Path, prefer_omegaconf: bool) -> None:
    """A mapping is returned as a dictionary."""
    path = tmp_path / "config.yml"
    path.write_text("lr: 0.1\nmodel:\n  size: 2\n")
    assert load_yaml(path, prefer_omegaconf) == {"lr": 0.1, "model": {"size": 2}}


@pytest.mark.parametrize("prefer_omegaconf", [True, False])
def test_load_yaml_reads_an_empty_file(tmp_path: Path, prefer_omegaconf: bool) -> None:
    """An empty file sets no parameter."""
    path = tmp_path / "config.yml"
    path.write_text("")
    assert load_yaml(path, prefer_omegaconf) == {}


@pytest.mark.parametrize("prefer_omegaconf", [True, False])
@pytest.mark.parametrize("content", ["- lr\n- size\n", "[]\n"], ids=["list", "empty-list"])
def test_load_yaml_rejects_a_list(tmp_path: Path, prefer_omegaconf: bool, content: str) -> None:
    """A list is refused, and the error names the file."""
    path = tmp_path / "config.yml"
    path.write_text(content)
    with pytest.raises(TypeError, match="config.yml.*list"):
        load_yaml(path, prefer_omegaconf)
