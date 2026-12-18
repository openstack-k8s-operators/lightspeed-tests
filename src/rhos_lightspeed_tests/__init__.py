"""RHOS Lightspeed test suite and shared utilities."""

import sys
from pathlib import Path

import pytest

from rhos_lightspeed_tests.lib.config import load_config

CONFIG_KEY = pytest.StashKey[dict]()


def pytest_addoption(parser):
    parser.addoption(
        "--config", metavar="PATH", help="Lightspeed YAML configuration file"
    )


def pytest_configure(config):
    if config.option.help:
        return
    path = config.getoption("--config")
    try:
        config.stash[CONFIG_KEY] = load_config(path)
    except ValueError as exc:
        raise pytest.UsageError(str(exc)) from exc


def main() -> int:
    """Run selected tests or the bundled suite, returning pytest's exit status."""
    return pytest.main(
        [
            "-c",
            str(Path(__file__).with_name("lightspeed_tests") / "pytest.ini"),
            # Apply testpaths from any working directory and keep the cache there.
            "--rootdir",
            str(Path.cwd()),
            "--pyargs",
            *sys.argv[1:],
        ],
        plugins=[__name__],
    )
