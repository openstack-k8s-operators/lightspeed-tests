"""Tests for the lightspeed-tests command."""

import sys
from unittest.mock import patch

import pytest
import requests

from rhos_lightspeed_tests import main
from rhos_lightspeed_tests.lib.config import load_config


def test_config_and_pytest_options(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("RHOS_LIGHTSPEED_URL", raising=False)
    (tmp_path / "config.yaml").write_text(
        """\
rhos_lightspeed:
  base_url: https:example.org
  timeout: 7
  verify_tls: true
"""
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "lightspeed-tests",
            "--config",
            "config.yaml",
            "-k",
            "query_returns_response",
            "--junitxml=results.xml",
            "rhos_lightspeed_tests.lightspeed_tests.integration.test_query_endpoint",
        ],
    )
    with patch.object(requests.Session, "post") as post:
        post.return_value.status_code = 200
        post.return_value.json.return_value = {"response": "OK"}
        assert main() == pytest.ExitCode.OK

    post.assert_called_once_with(
        "https://example.org/v1/query", json={"query": "What is OpenStack?"}, timeout=7
    )
    assert (tmp_path / "results.xml").is_file()


@pytest.mark.parametrize("contents", [None, "query: ["], ids=["missing", "malformed"])
def test_config_file_error_stops_collection(tmp_path, monkeypatch, capsys, contents):
    monkeypatch.chdir(tmp_path)
    if contents is not None:
        (tmp_path / "config.yaml").write_text(contents)
    monkeypatch.setattr(
        sys, "argv", ["lightspeed-tests", "--config", "config.yaml", "--collect-only"]
    )

    assert main() == pytest.ExitCode.USAGE_ERROR
    error = capsys.readouterr().err
    assert "config.yaml" in error
    assert "Traceback" not in error


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("RHOS_LIGHTSPEED_OPENSHIFT_TIMEOUT", "not-a-number"),
        ("RHOS_LIGHTSPEED_URL", "https://example.org/v1"),
        ("RHOS_LIGHTSPEED_PROMETHEUS_URL", "invalid"),
    ],
)
def test_invalid_override_names_variable_before_collection(
    tmp_path, monkeypatch, capsys, variable, value
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv(variable, value)
    monkeypatch.setattr(sys, "argv", ["lightspeed-tests", "--collect-only"])

    assert main() == pytest.ExitCode.USAGE_ERROR
    assert variable in capsys.readouterr().err


def test_help_with_invalid_environment(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("RHOS_LIGHTSPEED_OPENSHIFT_TIMEOUT", "not-a-number")
    monkeypatch.setattr(sys, "argv", ["lightspeed-tests", "--help"])

    assert main() == pytest.ExitCode.OK
    assert "--config" in capsys.readouterr().out


def test_default_config_loaded_once(tmp_path, monkeypatch):
    test_file = tmp_path / "test_settings.py"
    test_file.write_text(
        """\
import pytest

from rhos_lightspeed_tests.lightspeed_tests.conftest import config


@pytest.mark.parametrize("edit", ["first", "second"])
def test_settings(config, edit):
    assert config["goose"]["model"] == "original"
    config["goose"]["model"] = edit
"""
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("RHOS_LIGHTSPEED_MODEL", "original")
    monkeypatch.setattr(sys, "argv", ["lightspeed-tests", str(test_file)])

    with patch("rhos_lightspeed_tests.load_config", wraps=load_config) as load:
        assert main() == pytest.ExitCode.OK
    load.assert_called_once_with(None)
