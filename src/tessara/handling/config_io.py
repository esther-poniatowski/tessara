"""
tessara.handling.config_io
==========================

Configuration loading utilities.
"""

from pathlib import Path
from typing import Any


def load_yaml(path: str | Path, prefer_omegaconf: bool = True) -> dict[str, Any]:
    """
    Load configuration from YAML with optional OmegaConf resolution.

    Parameters
    ----------
    path : str | Path
        Path to the YAML file.
    prefer_omegaconf : bool, default True
        If True, try OmegaConf before PyYAML. If False, try PyYAML first.

    Returns
    -------
    dict[str, Any]
        Loaded configuration.

    Raises
    ------
    FileNotFoundError
        If the YAML file does not exist at *path*.
    ImportError
        If neither ``omegaconf`` nor ``pyyaml`` is installed.
    TypeError
        If the file holds a list, or a single value that PyYAML reads, instead of a mapping.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")

    loaders = ["omegaconf", "pyyaml"] if prefer_omegaconf else ["pyyaml", "omegaconf"]

    last_error: Exception | None = None
    for loader in loaders:
        # Each loader is imported in turn, so that one can replace the other if it is missing.
        config: Any
        try:
            if loader == "omegaconf":
                from omegaconf import OmegaConf  # pylint: disable=import-outside-toplevel

                config = OmegaConf.to_container(OmegaConf.load(path), resolve=True)
            else:
                import yaml  # pylint: disable=import-outside-toplevel

                with open(path, encoding="utf-8") as f:
                    config = yaml.safe_load(f)
        except ImportError as exc:
            last_error = exc
            continue
        if config is None:  # empty file
            return {}
        if not isinstance(config, dict):
            raise TypeError(
                f"Configuration file {path} must hold a mapping, got {type(config).__name__}."
            )
        return config

    raise ImportError(
        "Either 'omegaconf' or 'pyyaml' is required for YAML loading."
    ) from last_error
