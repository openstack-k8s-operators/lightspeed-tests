"""Configuration management for RHOS Lightspeed tests."""

from pathlib import Path
from typing import Annotated

import yaml
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    PositiveFloat,
    PositiveInt,
    ValidationError,
)
from pydantic_settings import BaseSettings


def _http_origin(value: str) -> str:
    url = HttpUrl(value)
    if url.path != "/" or any(
        part is not None
        for part in (url.username, url.password, url.query, url.fragment)
    ):
        raise ValueError(
            "expected an HTTP(S) origin with only a scheme, host and optional port"
        )
    return str(url).removesuffix("/")


def _optional_http_url(value: str) -> str:
    return str(HttpUrl(value)) if value else ""


class _Section(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        hide_input_in_errors=True,
        allow_inf_nan=False,
    )


class LightspeedStack(_Section):
    container: str = "lightspeed-service-api"
    label_selector: str = (
        "app.kubernetes.io/component=app-server,"
        "app.kubernetes.io/managed-by=openstack-lightspeed-operator"
    )


class Lightspeed(_Section):
    base_url: Annotated[str, AfterValidator(_http_origin)] = (
        "https://lightspeed-app-server:8443"
    )
    api_prefix: str = Field(default="/v1", pattern=r"^/")
    timeout: PositiveInt = 30
    verify_tls: bool = False
    namespace: str = "openstack-lightspeed"
    lightspeed_stack: LightspeedStack = LightspeedStack()


class Query(_Section):
    default_question: str = Field(default="What is OpenStack?", min_length=1)


class Goose(_Section):
    model: str = ""


class Prometheus(_Section):
    url: Annotated[str, AfterValidator(_optional_http_url)] = ""
    ca_cert_path: str = ""
    api_timeout: PositiveFloat = 10.0
    scrape_timeout: PositiveFloat = 120.0


_SERVICE_ACCOUNT_DIR = "/var/run/secrets/kubernetes.io/serviceaccount"


class OpenShift(_Section):
    service_account_token_path: str = f"{_SERVICE_ACCOUNT_DIR}/token"
    api_server_ca_cert_path: str = f"{_SERVICE_ACCOUNT_DIR}/ca.crt"
    kubeconfig_path: str = ""
    timeout: PositiveInt = 300


class AssistantPod(_Section):
    namespace: str = "openstack"
    name: str = "openstack-assistant"


class FileConfig(_Section):
    rhos_lightspeed: Lightspeed = Lightspeed()
    query: Query = Query()
    goose: Goose = Goose()
    prometheus: Prometheus = Prometheus()
    openshift: OpenShift = OpenShift()
    openstack_assistant_pod: AssistantPod = AssistantPod()


_ENV_NAMES = {
    "rhos_lightspeed.base_url": "RHOS_LIGHTSPEED_URL",
    "rhos_lightspeed.namespace": "RHOS_LIGHTSPEED_NAMESPACE",
    "rhos_lightspeed.token": "RHOS_LIGHTSPEED_TOKEN",
    "rhos_lightspeed.lightspeed_stack.container": "RHOS_LIGHTSPEED_STACK_CONTAINER",
    "rhos_lightspeed.lightspeed_stack.label_selector": "RHOS_LIGHTSPEED_STACK_LABEL_SELECTOR",
    "goose.model": "RHOS_LIGHTSPEED_MODEL",
}
for _section, _model in (
    ("prometheus", Prometheus),
    ("openshift", OpenShift),
    ("openstack_assistant_pod", AssistantPod),
):
    for _field in _model.model_fields:
        _ENV_NAMES[f"{_section}.{_field}"] = (
            f"RHOS_LIGHTSPEED_{_section}_{_field}".upper()
        )


class _AuthenticatedLightspeed(Lightspeed):
    token: str = Field(default="", repr=False)


class Config(FileConfig, BaseSettings, case_sensitive=True, env_nested_delimiter="__"):
    rhos_lightspeed: _AuthenticatedLightspeed = _AuthenticatedLightspeed()

    @classmethod
    def settings_customise_sources(
        cls, settings_cls, init_settings, env_settings, **kwargs
    ):
        # Adapt CI's existing names to the nested keys understood by BaseSettings.
        env_settings.env_vars = {
            path.replace(".", "__"): env_settings.env_vars[name]
            for path, name in _ENV_NAMES.items()
            if name in env_settings.env_vars
        }
        return env_settings, init_settings


def load_config(config_path: str | None = None) -> dict:
    values = {}
    if config_path is not None:
        try:
            with Path(config_path).open(encoding="utf-8") as f:
                file_config = FileConfig.model_validate(yaml.safe_load(f), strict=True)
            values = file_config.model_dump(exclude_unset=True)
        except (OSError, UnicodeError, yaml.YAMLError, ValidationError) as exc:
            raise ValueError(f"Cannot load configuration {config_path}: {exc}") from exc

    try:
        return Config(**values).model_dump()
    except ValidationError as exc:
        # The file has already been validated. Show the CI variable to correct.
        errors = [
            f"{_ENV_NAMES['.'.join(error['loc'])]}: {error['msg']}"
            for error in exc.errors(include_input=False)
        ]
        raise ValueError("Invalid environment variable: " + "; ".join(errors)) from exc
