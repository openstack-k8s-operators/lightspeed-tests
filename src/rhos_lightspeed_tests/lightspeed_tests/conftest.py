"""Shared pytest fixtures."""

from copy import deepcopy

import pytest

import rhos_lightspeed_tests as runner
from rhos_lightspeed_tests.lib.client import RHOSLightspeedClient


def pytest_addoption(pluginmanager):
    # Direct pytest runs load the same plugin that the CLI registers at startup.
    if not pluginmanager.is_registered(runner):
        pluginmanager.register(runner, runner.__name__)


@pytest.fixture
def config(pytestconfig):
    return deepcopy(pytestconfig.stash[runner.CONFIG_KEY])


@pytest.fixture
def client(config):
    ls = config["rhos_lightspeed"]
    return RHOSLightspeedClient(
        base_url=ls["base_url"],
        api_prefix=ls["api_prefix"],
        token=ls["token"],
        timeout=ls["timeout"],
        verify_tls=ls["verify_tls"],
    )
