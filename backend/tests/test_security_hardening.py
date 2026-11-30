"""Regression tests for the security hardening added on 30 November 2026."""

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

import auth
import security_routes
from deployment_config import build_deployer_config
from deployer.k3s_conf import JobPipelineBuilder, PaaSManifestBuilder


COMMIT = "0123456789abcdef0123456789abcdef01234567"


def _project():
    return {
        "project_id": "proj-1",
        "user_id": "2105001",
        "project_name": "My App",
        "repo_url": "https://github.com/student/app.git",
        "instance_size": "small",
    }


def test_build_is_pinned_to_the_scanned_commit():
    config = build_deployer_config(_project(), {"deployment_id": "dep-1", "commit_sha": COMMIT})
    assert config["git_commit"] == COMMIT
    assert config["image"] == "my-app-2105001-build:0123456789ab"


def test_invalid_commit_falls_back_to_branch_build():
    config = build_deployer_config(_project(), {"deployment_id": "dep-1", "commit_sha": "main"})
    assert config["git_commit"] is None
    assert config["image"].endswith(":latest")


def test_build_job_carries_no_plain_secrets():
    builder = JobPipelineBuilder("app", namespace="2105001")
    builder.apply_git_cloner(
        "https://github.com/student/private.git",
        github_secret_name="app-2105001-build-job-git-token",
        commit=COMMIT,
    )
    builder.apply_kaniko_build(image_destination="app-2105001-build:0123456789ab")
    container = builder.build()["spec"]["template"]["spec"]["containers"][0]

    assert "envFrom" not in container  # deployer-only tokens are not exposed
    env = {item["name"]: item for item in container["env"]}
    assert env["GIT_COMMIT"]["value"] == COMMIT
    assert "GIT_TOKEN" not in env
    for key in ("GITHUB_TOKEN", "HARBOR_USER", "HARBOR_PASS"):
        assert "value" not in env[key]
        assert "secretKeyRef" in env[key]["valueFrom"]


def test_application_container_drops_capabilities():
    manifest = PaaSManifestBuilder({
        "app_name": "app",
        "namespace": "2105001",
        "image": "app-2105001-build:0123456789ab",
        "container_port": 8080,
    }).build_deployment()
    container = manifest["spec"]["template"]["spec"]["containers"][0]
    assert container["securityContext"]["allowPrivilegeEscalation"] is False
    assert container["securityContext"]["capabilities"]["drop"] == ["ALL"]


def _request(headers):
    return SimpleNamespace(headers=headers)


@pytest.fixture
def frontend_url(monkeypatch):
    monkeypatch.setattr(
        auth.GitHubAppSettings, "from_env",
        classmethod(lambda cls, **_: SimpleNamespace(frontend_url="https://paas.example")),
    )


def test_same_origin_check_rejects_requests_without_origin_or_referer(frontend_url):
    with pytest.raises(HTTPException) as error:
        auth.enforce_same_origin(_request({}))
    assert error.value.status_code == 403


def test_same_origin_check_accepts_matching_origin_or_referer(frontend_url):
    auth.enforce_same_origin(_request({"origin": "https://paas.example"}))
    auth.enforce_same_origin(_request({"referer": "https://paas.example/projects/1"}))
    with pytest.raises(HTTPException):
        auth.enforce_same_origin(_request({"origin": "https://evil.example"}))


def test_security_events_are_scoped_to_the_signed_in_student(monkeypatch):
    captured = {}

    class Cursor:
        def sort(self, *_):
            return self

        def limit(self, _):
            return []

    class Events:
        def find(self, query, _projection):
            captured["query"] = query
            return Cursor()

    monkeypatch.setattr(security_routes, "security_events_col", lambda: Events())
    router = security_routes.create_security_router()
    list_events = next(route.endpoint for route in router.routes if route.path.endswith("/events"))

    list_events(limit=50, user={"user_id": "2105001", "namespace": "2105001"})
    assert captured["query"] == {"k8s_namespace": "2105001"}


def test_security_events_require_login():
    router = security_routes.create_security_router()
    route = next(route for route in router.routes if route.path.endswith("/events"))
    dependencies = [dep.call for dep in route.dependant.dependencies]
    assert auth.require_user in dependencies
