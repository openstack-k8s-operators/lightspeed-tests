# rhos-lightspeed-tests

Test suite for RHOS Lightspeed in RHOSO environments.

## Installation

Python 3.12 is required. Install from a cloned repo:

```bash
uv sync
source .venv/bin/activate
```

Or install the standalone command directly from GitHub:

```bash
uv tool install --python 3.12 git+https://github.com/openstack-k8s-operators/lightspeed-tests.git
```

The package includes the tests. Once installed,
`lightspeed-tests` works from any directory. `lightspeed-test` is also available
as an alias.

## Configuration

Run `lightspeed-tests` with the built-in settings, or use `--config` to
override individual settings for a deployment. Relative paths start in the
current directory. For example, save this as `lightspeed-tests-config.yaml`:

```yaml
rhos_lightspeed:
  base_url: https://lightspeed.example.org
  verify_tls: true
```

```bash
lightspeed-tests --config lightspeed-tests-config.yaml
lightspeed-tests --config lightspeed-tests-config.yaml -k query_returns_response
```

The command uses the following [defaults](src/rhos_lightspeed_tests/lib/config.py)
for settings omitted from the YAML. The file must contain a mapping.
Missing files, unknown keys and invalid values stop the run before pytest
collects tests. Use an HTTP(S) origin for `base_url`, a path starting with
`/` for `api_prefix`, a YAML boolean for `verify_tls`, and a nonempty
`default_question`. Timeouts are positive numbers of seconds. Lightspeed
and OpenShift timeouts must be integers.

| Section | Setting | Default |
| --- | --- | --- |
| `rhos_lightspeed` | `base_url` | `https://lightspeed-app-server:8443` |
| `rhos_lightspeed` | `api_prefix`, `timeout`, `verify_tls` | `/v1`, `30`, `false` |
| `rhos_lightspeed` | `namespace` | `openstack-lightspeed` |
| `rhos_lightspeed.lightspeed_stack` | `container` | `lightspeed-service-api` |
| `rhos_lightspeed.lightspeed_stack` | `label_selector` | `app.kubernetes.io/component=app-server,app.kubernetes.io/managed-by=openstack-lightspeed-operator` |
| `query` | `default_question` | `What is OpenStack?` |
| `goose` | `model` | Empty |
| `prometheus` | `url` (HTTP or HTTPS), `ca_cert_path` | Empty |
| `prometheus` | `api_timeout`, `scrape_timeout` | `10`, `120` |
| `openshift` | `service_account_token_path` | `/var/run/secrets/kubernetes.io/serviceaccount/token` |
| `openshift` | `api_server_ca_cert_path` | `/var/run/secrets/kubernetes.io/serviceaccount/ca.crt` |
| `openshift` | `kubeconfig_path`, `timeout` | Empty, `300` |
| `openstack_assistant_pod` | `namespace`, `name` | `openstack`, `openstack-assistant` |

### Environment overrides

Supported environment variables take precedence over the YAML and the built-in
defaults. For example, if the file points to staging and `RHOS_LIGHTSPEED_URL`
points to the lab, the tests use the lab.
Supply the bearer token only through `RHOS_LIGHTSPEED_TOKEN`. For example:

```bash
export RHOS_LIGHTSPEED_URL="https://localhost:8443"
export RHOS_LIGHTSPEED_TOKEN="<Lightspeed bearer token>"
export RHOS_LIGHTSPEED_MODEL="<same value as Goose LIGHTSPEED_MODEL>"
```

`RHOS_LIGHTSPEED_URL` overrides `rhos_lightspeed.base_url` and
`RHOS_LIGHTSPEED_MODEL` overrides `goose.model`. With the test-operator playbook,
supply `lightspeed_model`. For Goose API tests, set the model to the Goose
container's `LIGHTSPEED_MODEL` value.

For `prometheus`, `openshift` and `openstack_assistant_pod`, use
`RHOS_LIGHTSPEED_<SECTION>_<FIELD>` in uppercase, for example
`RHOS_LIGHTSPEED_PROMETHEUS_SCRAPE_TIMEOUT`. See the Assistant example below
for namespace and stack overrides.

If you run the tests outside of OpenShift, you need to have a running port forward
for the `lightspeed-app-server` service. For example:

```
oc port-forward -n openstack-lightspeed svc/lightspeed-app-server 8443:8443
```

Telemetry tests are excluded by default. To run them, deploy Lightspeed and
enable its metrics collection through telemetry-operator. Configure the
Lightspeed URL and token above, then set a reachable Prometheus URL. TLS
verification is enabled by default. For an internal CA, set
`RHOS_LIGHTSPEED_PROMETHEUS_CA_CERT_PATH` (`prometheus.ca_cert_path`) to its
PEM CA bundle:

```bash
export RHOS_LIGHTSPEED_PROMETHEUS_URL="https://metric-storage-prometheus.openstack.svc:9090"
export RHOS_LIGHTSPEED_PROMETHEUS_CA_CERT_PATH="/path/to/prometheus-ca.pem"
lightspeed-tests -m telemetry
```

If you run the telemetry test outside of OpenShift, you need to have a running port forward
for the `metric-storage-prometheus` service. For example:

```
oc port-forward -n openstack svc/metric-storage-prometheus 9090:9090
```

Map `metric-storage-prometheus.openstack.svc` to `127.0.0.1` in your local
hosts file and keep the service hostname in the URL above so TLS hostname
verification succeeds. Export the OpenStack control plane CA bundle locally:

```bash
oc -n openstack get secret combined-ca-bundle \
  -o jsonpath='{.data.tls-ca-bundle\.pem}' | base64 --decode > prometheus-ca.pem
export RHOS_LIGHTSPEED_PROMETHEUS_CA_CERT_PATH="$PWD/prometheus-ca.pem"
```

## Running tests

The command accepts pytest options and returns pytest's exit status. In a uv
checkout, prefix the commands below with `uv run`. An explicit `-m` expression
replaces the default `not telemetry` filter. For example, `-m "not llm_dependent"`
also includes telemetry; use `-m "not llm_dependent and not telemetry"` to exclude
both groups.

```bash
# Run the default suite (excludes telemetry)
lightspeed-tests

# Run all tests, including telemetry (requires Prometheus configuration)
lightspeed-tests -m ""

# Run integration tests only
lightspeed-tests -k integration

# Run one installed test module
lightspeed-tests rhos_lightspeed_tests.lightspeed_tests.integration.test_query_endpoint

# Run one test file from a checkout
lightspeed-tests src/rhos_lightspeed_tests/lightspeed_tests/integration/test_query_endpoint.py

# Run Goose API tests
lightspeed-tests -k goose

# Run tests for OpenStack Assistant (goose). Some of the OpenStack Assistant
# tests (marked with openstack_assistant) require the following:
#   * lightspeed-stack running with log level DEBUG (configurable on the
#     OpenStackLightspeed CR via .spec.lcore.logLevel)
#   * OpenShift credentials with pods/list, pods/log and pods/exec
#     permissions.
#   * Run file-search tests sequentially only, without other requests to the same
#     Lightspeed instance. The log check uses a time window and cannot
#     distinguish a test's file_search call from another request's call.
#
# The following environment variables configure the OpenStack Assistant test:
#   * RHOS_LIGHTSPEED_OPENSHIFT_SERVICE_ACCOUNT_TOKEN_PATH: sets the path to
#     the in-cluster service-account token used to authenticate OpenShift API
#     calls.
#   * RHOS_LIGHTSPEED_OPENSHIFT_API_SERVER_CA_CERT_PATH: sets the path to
#     the cluster CA certificate used to verify the API server.
#   * RHOS_LIGHTSPEED_OPENSHIFT_KUBECONFIG_PATH: sets the kubeconfig used for
#     OpenShift API access when the test is run outside the cluster.
#   * RHOS_LIGHTSPEED_OPENSHIFT_TIMEOUT: sets the maximum time, in seconds,
#     the test allows for OpenShift API operations.
#   * RHOS_LIGHTSPEED_OPENSTACK_ASSISTANT_POD_NAMESPACE: sets the namespace of
#     the OpenStack Assistant pod that the test connects to.
#   * RHOS_LIGHTSPEED_OPENSTACK_ASSISTANT_POD_NAME: sets the name of the
#     OpenStack Assistant pod that the test connects to.
#   * RHOS_LIGHTSPEED_NAMESPACE: sets the namespace the OpenStack Lightspeed
#     pods run in (default: openstack-lightspeed).
#   * RHOS_LIGHTSPEED_STACK_CONTAINER: sets the container running the
#     lightspeed-stack service inside the pod.
#   * RHOS_LIGHTSPEED_STACK_LABEL_SELECTOR: sets the selector matching the
#     lightspeed-stack app-server pods.
lightspeed-tests -m openstack_assistant

# Skip Goose tests that require a real LLM's answer content
lightspeed-tests -k goose -m "not llm_dependent"

# Verify test discovery without contacting a service
lightspeed-tests --collect-only

# Choose a different JUnit XML report path
lightspeed-tests --junitxml=results.xml
```

Integration tests require a deployed Lightspeed service. Goose tests also
require a configured model.

## Adding tests

1. Create test file in the appropriate directory:
   - `src/rhos_lightspeed_tests/tests/lib/` - Fast, isolated tests for shared library code
   - `src/rhos_lightspeed_tests/lightspeed_tests/integration/` - Tests requiring a deployed service
   - `src/rhos_lightspeed_tests/lightspeed_tests/e2e/` - Full end-to-end scenarios

2. Use the shared fixtures from `conftest.py`:
   ```python
   class TestMyFeature:
       def test_something(self, client, config):
           response = client.query("my question")
           assert response.status_code == 200
   ```

3. Run: `uv run lightspeed-tests -k test_my_feature`

Build a source distribution and wheel with `uv build`.

## Project structure

```
rhos-lightspeed-tests/
├── src/rhos_lightspeed_tests/       # Installed package
│   ├── __init__.py                  # lightspeed-tests entry point
│   ├── lib/                         # Shared test library
│   │   ├── acp.py                   # OpenStack Assistant ACP client
│   │   ├── client.py                # API client (query, health)
│   │   ├── config.py                # Validates YAML and applies environment overrides
│   │   └── openshift.py             # OpenShift cluster access helpers
│   ├── lightspeed_tests/            # Service-facing test suite
│   │   ├── conftest.py              # Shared fixtures (config, client)
│   │   ├── pytest.ini               # Bundled pytest settings and default suite
│   │   ├── integration/             # Tests requiring a deployed service
│   │   └── e2e/                     # Full end-to-end scenarios
│   └── tests/
│       └── lib/                     # Unit tests for shared library code
├── pyproject.toml
└── README.md
```
