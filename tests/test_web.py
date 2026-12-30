import http.client
import json
import socket
import threading
from http.server import ThreadingHTTPServer

import pytest

from infra_guide.preferences import PreferencesStore
from infra_guide.web import TOKEN_HEADER, WebCommandCenter, WebCommandCenterBackend


class DummyInspector:
    def inspect(self, include_state=False):
        return {
            "cwd": "/tmp/app",
            "workspace": "default",
            "readiness": "ready",
            "readiness_label": "Ready to operate",
            "recommendation": "Run doctor, plan, then apply.",
            "tf_file_count": 4,
            "tfvars_file_count": 1,
            "module_block_count": 2,
            "backend_configured": True,
            "lock_file_present": True,
            "state_present": True if include_state else None,
        }


class DummyRunner:
    def format_command(self, command_name, args):
        if args:
            return "tofu {0} {1}".format(command_name, " ".join(args))
        return "tofu {0}".format(command_name)

    def execute_capture(self, command_name, args):
        return {
            "success": True,
            "exit_code": 0,
            "stdout": "ok",
            "stderr": "",
            "command": self.format_command(command_name, args),
            "duration_seconds": 0.2,
        }


class DummyStateExplorer:
    def list_resources(self):
        return [{"address": "aws_instance.web", "type": "aws_instance"}]

    def get_state_stats(self):
        return {
            "total_resources": 1,
            "resource_types": 1,
            "has_state": True,
            "terraform_version": "1.7.0",
        }

    def show_resource_detail(self, resource_address):
        if resource_address == "aws_instance.web":
            return 'id = "i-123456"'
        return None


class DummyWorkspaceManager:
    def list_workspaces(self):
        return {
            "success": True,
            "workspaces": ["default", "dev"],
            "current": "default",
            "count": 2,
        }

    def create_workspace(self, name):
        return {"success": True, "exit_code": 0, "stdout": name, "stderr": ""}

    def select_workspace(self, name):
        return {"success": True, "exit_code": 0, "stdout": name, "stderr": ""}

    def delete_workspace(self, name):
        return {"success": True, "exit_code": 0, "stdout": name, "stderr": ""}


class DummyValidator:
    def run_all_checks(self):
        return {
            "checks": [
                {
                    "name": "Configuration Files",
                    "status": "pass",
                    "message": "Found 4 .tf file(s)",
                }
            ],
            "total": 1,
            "passed": 1,
            "warnings": 0,
            "failed": 0,
            "all_passed": True,
        }


class DummyDriftDetector:
    def detect_drift(self):
        return {
            "success": True,
            "drift_detected": False,
            "drift_count": 0,
            "drifted_resources": [],
        }


class DummyCICDRunner:
    def run_pipeline_capture(self, skip_init=False, skip_validation=False, output_file="tfplan"):
        return {
            "success": True,
            "steps": [],
            "plan_file": output_file,
            "has_changes": False,
        }


class DummyCostEstimator:
    def estimate_apply_cost(self, command_args=None):
        return {
            "status": "warning",
            "title": "Cost preview unavailable",
            "summary": "Plan data is missing.",
            "details": ["Run plan --out tfplan first."],
            "exact_estimate_available": False,
            "confidence": "low",
            "impact": "unknown",
        }


def build_backend(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    preferences = PreferencesStore()
    services = {
        "inspector": DummyInspector(),
        "runner": DummyRunner(),
        "state_explorer": DummyStateExplorer(),
        "workspace_manager": DummyWorkspaceManager(),
        "validator": DummyValidator(),
        "drift_detector": DummyDriftDetector(),
        "cicd_runner": DummyCICDRunner(),
        "cost_estimator": DummyCostEstimator(),
        "preferences": preferences,
    }
    return WebCommandCenterBackend("tofu", "OpenTofu v1.0.0", services)


def test_web_backend_context_includes_theme_and_state(monkeypatch, tmp_path):
    backend = build_backend(monkeypatch, tmp_path)

    context = backend.get_context()

    assert context["theme_name"] == "hacker"
    assert context["state"]["resource_count"] == 1
    assert context["runner_commands"][0]["name"] == "init"


def test_web_backend_requires_confirmation_for_apply(monkeypatch, tmp_path):
    backend = build_backend(monkeypatch, tmp_path)

    result = backend.run_command("apply", "--plan-file tfplan", confirm_execution=False)

    assert result["success"] is False
    assert result["exit_code"] == 2


def test_web_backend_records_runner_history(monkeypatch, tmp_path):
    backend = build_backend(monkeypatch, tmp_path)

    result = backend.run_command("plan", "--out tfplan", confirm_execution=False)
    history = backend.services["preferences"].get_history(limit=1)

    assert result["success"] is True
    assert history[0]["command_name"] == "plan"
    assert history[0]["args"] == ["-out=tfplan"]


# ── HTTP access control ───────────────────────────────────────────────────────

DESTROY = {"command_name": "destroy", "raw_args": "", "confirm_execution": True}


@pytest.fixture()
def start_server(monkeypatch, tmp_path):
    """Start the real HTTP handler and return (app, send, executed commands)."""
    servers = []

    def _start(host="127.0.0.1"):
        services = build_backend(monkeypatch, tmp_path).services
        executed = []
        run = services["runner"].execute_capture

        def _record(command_name, args):
            executed.append(command_name)
            return run(command_name, args)

        services["runner"].execute_capture = _record
        app = WebCommandCenter("tofu", "v1", services, host=host, open_browser=False)
        server = ThreadingHTTPServer(("127.0.0.1", 0), app._build_handler())
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        port = server.server_address[1]

        def _send(method, path, body=None, token=None, **headers):
            headers = {name.replace("_", "-"): value for name, value in headers.items()}
            headers.setdefault("Host", "127.0.0.1:{0}".format(port))
            if token is not None:
                headers[TOKEN_HEADER] = token
            connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            payload = None if body is None else json.dumps(body)
            connection.request(method, path, payload, headers)
            response = connection.getresponse()
            result = response.status, response.read()
            connection.close()
            return result

        return app, _send, executed

    yield _start
    for server in servers:
        server.shutdown()
        server.server_close()


def test_api_runs_command_with_valid_token(start_server):
    app, send, executed = start_server()
    status, _ = send("POST", "/api/run", DESTROY, token=app.token)
    assert status == 200
    assert executed == ["destroy"]


@pytest.mark.parametrize("token", [None, "", "wrong"])
def test_api_rejects_missing_or_wrong_token(start_server, token):
    _, send, executed = start_server()
    assert send("POST", "/api/run", DESTROY, token=token)[0] == 403
    assert send("GET", "/api/context", token=token)[0] == 403
    assert executed == []


@pytest.mark.parametrize(
    "headers",
    [
        {"Origin": "https://evil.example"},
        {"Origin": "null"},
        {"Host": "evil.example"},
        {"Host": "evil.example", "Origin": "http://evil.example"},
    ],
)
def test_api_rejects_foreign_origin_or_host_even_with_token(start_server, headers):
    app, send, executed = start_server()
    assert send("POST", "/api/run", DESTROY, token=app.token, **headers)[0] == 403
    assert executed == []


def test_api_accepts_same_origin(start_server):
    app, send, _ = start_server()
    headers = {"Host": "localhost:9000", "Origin": "http://localhost:9000"}
    assert send("GET", "/api/context", token=app.token, **headers)[0] == 200


def test_network_bind_allows_other_hostnames_but_still_needs_token(start_server):
    app, send, _ = start_server(host="0.0.0.0")
    assert send("GET", "/api/context", token=app.token, Host="box.lan:8765")[0] == 200
    assert send("GET", "/api/context", Host="box.lan:8765")[0] == 403


def test_page_loads_without_token_and_does_not_leak_it(start_server):
    app, send, _ = start_server()
    status, body = send("GET", "/")
    assert status == 200
    assert app.token.encode() not in body


def test_non_object_json_body_is_rejected(start_server):
    app, send, _ = start_server()
    assert send("POST", "/api/run", ["destroy"], token=app.token)[0] == 400


def test_web_refuses_to_run_hidden_placeholder(monkeypatch, tmp_path):
    backend = build_backend(monkeypatch, tmp_path)
    assert backend.run_command("plan", "--var pw=hunter2")["success"] is True
    saved = backend.get_context()["history"][0]
    assert "hunter2" not in json.dumps(saved)

    result = backend.run_command("plan", saved["raw_args"])

    assert result["success"] is False
    assert "not saved" in result["error"]
    assert len(backend.services["preferences"].get_history()) == 1


def test_serve_explains_port_in_use(capsys):
    with socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        port = busy.getsockname()[1]
        app = WebCommandCenter("tofu", "1.0", {}, port=port, theme_name="neon")
        assert app.serve() == 1
    captured = capsys.readouterr()
    assert f"port {port} is already in use" in captured.err
    assert "token" not in captured.out


def test_serve_explains_invalid_port(capsys):
    app = WebCommandCenter("tofu", "1.0", {}, port=99999, theme_name="neon")
    assert app.serve() == 1
    assert "could not listen on 127.0.0.1:99999" in capsys.readouterr().err
