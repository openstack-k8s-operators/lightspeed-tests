"""Tests for Lightspeed YAML configuration and environment overrides."""

import os

import pytest
import yaml

from rhos_lightspeed_tests.lib.config import load_config


@pytest.fixture(autouse=True)
def clear_environment(monkeypatch):
    for name in list(os.environ):
        if name.startswith("RHOS_LIGHTSPEED_"):
            monkeypatch.delenv(name)


def test_default_config():
    config = load_config()

    assert config["rhos_lightspeed"]["base_url"] == "https://lightspeed-app-server:8443"
    assert config["rhos_lightspeed"]["token"] == ""
    assert config["openstack_assistant_pod"]["name"] == "openstack-assistant"


@pytest.mark.parametrize("contents", ["", "[]", "query: []"])
def test_invalid_config_structure(tmp_path, contents):
    path = tmp_path / "config.yaml"
    path.write_text(contents)

    with pytest.raises(ValueError) as exc:
        load_config(str(path))
    assert str(path) in str(exc.value)


@pytest.mark.parametrize(
    ("env_model", "expected"),
    [(None, "lab-model"), ("ci-model", "ci-model"), ("", "")],
)
def test_goose_model_precedence(tmp_path, monkeypatch, env_model, expected):
    path = tmp_path / "lab.yaml"
    path.write_text("goose:\n  model: lab-model\n")
    if env_model is not None:
        monkeypatch.setenv("RHOS_LIGHTSPEED_MODEL", env_model)

    assert load_config(str(path))["goose"]["model"] == expected


def test_environment_overrides(tmp_path, monkeypatch):
    path = tmp_path / "config.yaml"
    path.write_text("rhos_lightspeed:\n  base_url: https://file.example.org\n")
    monkeypatch.setenv("RHOS_LIGHTSPEED_URL", "https://example.org")
    monkeypatch.setenv("RHOS_LIGHTSPEED_TOKEN", "test-value")
    monkeypatch.setenv("RHOS_LIGHTSPEED_MODEL", "test-model")
    monkeypatch.setenv("RHOS_LIGHTSPEED_NAMESPACE", "test-ns")
    monkeypatch.setenv("RHOS_LIGHTSPEED_STACK_CONTAINER", "api")
    monkeypatch.setenv("RHOS_LIGHTSPEED_STACK_LABEL_SELECTOR", "app=test")
    monkeypatch.setenv(
        "RHOS_LIGHTSPEED_PROMETHEUS_URL", "https://Metrics.Example.org/monitoring"
    )
    monkeypatch.setenv("RHOS_LIGHTSPEED_PROMETHEUS_API_TIMEOUT", "2.5")
    monkeypatch.setenv("RHOS_LIGHTSPEED_OPENSHIFT_TIMEOUT", "45")
    monkeypatch.setenv("RHOS_LIGHTSPEED_OPENSTACK_ASSISTANT_POD_NAME", "assistant")

    config = load_config(str(path))

    ls = config["rhos_lightspeed"]
    assert ls["base_url"] == "https://example.org"
    assert ls["token"] == os.environ["RHOS_LIGHTSPEED_TOKEN"]
    assert ls["namespace"] == "test-ns"
    assert ls["lightspeed_stack"] == {"container": "api", "label_selector": "app=test"}
    assert config["goose"]["model"] == "test-model"
    assert config["prometheus"]["url"] == "https://metrics.example.org/monitoring"
    assert config["prometheus"]["api_timeout"] == 2.5
    assert config["openshift"]["timeout"] == 45
    assert config["openstack_assistant_pod"]["name"] == "assistant"


@pytest.mark.parametrize(
    ("section", "key", "value"),
    [
        ("rhos_lightspeed", "base_url", "invalid"),
        ("rhos_lightspeed", "base_url", "https://example.org/v1"),
        ("rhos_lightspeed", "base_url", "https://example.org/?project=lab"),
        ("rhos_lightspeed", "base_url", "https://example.org/#lab"),
        ("rhos_lightspeed", "base_url", "https://user@example.org"),
        ("rhos_lightspeed", "verify_tls", "false"),
        ("rhos_lightspeed", "timeout", True),
        ("rhos_lightspeed", "lightspeed_stack", []),
        ("rhos_lightspeed", "token", "dummy"),
        ("query", "default_question", ""),
        ("prometheus", "scrape_timeout", -1),
        ("openshift", "timout", 5),
    ],
)
def test_invalid_field(tmp_path, section, key, value):
    config = {section: {key: value}}
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(config))

    with pytest.raises(ValueError) as exc:
        load_config(str(path))

    assert str(path) in str(exc.value)
    assert f"{section}.{key}" in str(exc.value)


def test_invalid_yaml_is_reported_even_with_env_override(tmp_path, monkeypatch):
    path = tmp_path / "lab.yaml"
    path.write_text("rhos_lightspeed:\n  base_url: invalid\n")
    monkeypatch.setenv("RHOS_LIGHTSPEED_URL", "https://env.example.org")

    with pytest.raises(ValueError, match="rhos_lightspeed.base_url") as exc:
        load_config(str(path))
    assert str(path) in str(exc.value)
