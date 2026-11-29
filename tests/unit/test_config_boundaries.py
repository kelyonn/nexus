"""Boundary tables for nexus.yaml validation.

test_config.py has one invalid-input test per rule. These tables pin the
edges of each rule: the values just inside and just outside every pattern
and numeric range. Every value that passes here ends up rendered into a
Kubernetes manifest, so a regex loosened by accident should fail loudly.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from nexus_cli.core import config
from nexus_cli.core.output import NexusError

VALID_APP = {
    "name": "my-webapp",
    "image": "myrepo/app:latest",
    "port": 3000,
    "healthPath": "/health",
}
VALID_PLATFORM = {
    "repoURL": "https://github.com/user/repo.git",
    "branch": "main",
}


def _load(
    tmp_path: Path, app: dict | None = None, platform: dict | None = None
) -> config.NexusConfig:
    p = tmp_path / "nexus.yaml"
    p.write_text(yaml.safe_dump({"app": app or VALID_APP, "platform": platform or VALID_PLATFORM}))
    return config.load(p)


def _rejects(tmp_path: Path, field: str, **kw: dict) -> None:
    with pytest.raises(NexusError) as exc_info:
        _load(tmp_path, **kw)
    assert field in exc_info.value.why


# --- app.image: registry/path:tag, tag required ---


@pytest.mark.parametrize(
    "image",
    [
        "nginx:1.27",
        "ghcr.io/kelyonn/app:v1.2.3",
        "registry.example.com:5000/team/app:sha-abc123",
        "localhost/app:dev",
        "localhost:5000/app:dev",  # a local Kind registry
        "my_org/my.app:latest",
    ],
)
def test_image_accepts(tmp_path: Path, image: str) -> None:
    assert _load(tmp_path, app={**VALID_APP, "image": image}).app.image == image


@pytest.mark.parametrize(
    "image",
    [
        "nginx",  # no tag: would silently mean :latest
        "nginx:",  # empty tag
        "nginx@sha256:abc",  # digest without a tag is not supported by the schema
        "my app:latest",  # whitespace
        "app:v1;rm -rf /",  # shell metacharacters in the tag
        "host:port/app:v1",  # a registry port must be numeric
    ],
)
def test_image_rejects(tmp_path: Path, image: str) -> None:
    _rejects(tmp_path, "image", app={**VALID_APP, "image": image})


# --- resources: Kubernetes CPU and memory quantities ---


@pytest.mark.parametrize("cpu", ["100m", "1", "0.5", "2.25", "1500m"])
def test_cpu_accepts(tmp_path: Path, cpu: str) -> None:
    app = {
        **VALID_APP,
        "resources": {
            "requests": {"cpu": cpu, "memory": "128Mi"},
            "limits": {"cpu": "2", "memory": "1Gi"},
        },
    }
    assert _load(tmp_path, app=app).app.resources.requests.cpu == cpu


@pytest.mark.parametrize("cpu", ["100 m", "m", "-1", "0.5m", "1core", ""])
def test_cpu_rejects(tmp_path: Path, cpu: str) -> None:
    app = {
        **VALID_APP,
        "resources": {
            "requests": {"cpu": cpu, "memory": "128Mi"},
            "limits": {"cpu": "2", "memory": "1Gi"},
        },
    }
    _rejects(tmp_path, "cpu", app=app)


@pytest.mark.parametrize("memory", ["128Mi", "1Gi", "512M", "1048576", "2Ti", "64Ki"])
def test_memory_accepts(tmp_path: Path, memory: str) -> None:
    app = {
        **VALID_APP,
        "resources": {
            "requests": {"cpu": "100m", "memory": memory},
            "limits": {"cpu": "2", "memory": "4Ti"},
        },
    }
    assert _load(tmp_path, app=app).app.resources.requests.memory == memory


@pytest.mark.parametrize("memory", ["128MB", "1.5Gi", "Mi", "128 Mi", "-128Mi"])
def test_memory_rejects(tmp_path: Path, memory: str) -> None:
    app = {
        **VALID_APP,
        "resources": {
            "requests": {"cpu": "100m", "memory": memory},
            "limits": {"cpu": "2", "memory": "1Gi"},
        },
    }
    _rejects(tmp_path, "memory", app=app)


# --- platform.repoURL: HTTPS or SSH git URLs only ---


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/user/repo",
        "https://gitlab.example.com:8443/group/sub/repo.git",
        "git@github.com:user/repo.git",
        "ssh://git@github.com/user/repo.git",
    ],
)
def test_repo_url_accepts(tmp_path: Path, url: str) -> None:
    assert _load(tmp_path, platform={**VALID_PLATFORM, "repoURL": url}).platform.repoURL == url


@pytest.mark.parametrize(
    "url",
    [
        "http://github.com/user/repo.git",  # plaintext HTTP
        "github.com/user/repo",  # no scheme
        "file:///tmp/repo",  # local path, not a remote ArgoCD can pull
        "https://github.com/user/repo.git; curl evil",  # trailing shell
    ],
)
def test_repo_url_rejects(tmp_path: Path, url: str) -> None:
    _rejects(tmp_path, "repoURL", platform={**VALID_PLATFORM, "repoURL": url})


# --- platform.chaosSchedule: a 5-field cron expression ---


@pytest.mark.parametrize("cron", ["*/30 * * * *", "0 3 * * 1-5", "15,45 * * * *", "0 0 1 * *"])
def test_cron_accepts(tmp_path: Path, cron: str) -> None:
    assert (
        _load(tmp_path, platform={**VALID_PLATFORM, "chaosSchedule": cron}).platform.chaosSchedule
        == cron
    )


@pytest.mark.parametrize("cron", ["* * * *", "* * * * * *", "@hourly", "0 3 * * MON"])
def test_cron_rejects(tmp_path: Path, cron: str) -> None:
    _rejects(tmp_path, "chaosSchedule", platform={**VALID_PLATFORM, "chaosSchedule": cron})


# --- numeric ranges ---


@pytest.mark.parametrize("port", [1, 80, 65535])
def test_port_accepts_range_edges(tmp_path: Path, port: int) -> None:
    assert _load(tmp_path, app={**VALID_APP, "port": port}).app.port == port


@pytest.mark.parametrize("port", [0, 65536, -1])
def test_port_rejects_out_of_range(tmp_path: Path, port: int) -> None:
    _rejects(tmp_path, "port", app={**VALID_APP, "port": port})


@pytest.mark.parametrize("replicas", [1, 20])
def test_replicas_accepts_range_edges(tmp_path: Path, replicas: int) -> None:
    assert _load(tmp_path, app={**VALID_APP, "replicas": replicas}).app.replicas == replicas


@pytest.mark.parametrize("replicas", [0, 21])
def test_replicas_rejects_out_of_range(tmp_path: Path, replicas: int) -> None:
    _rejects(tmp_path, "replicas", app={**VALID_APP, "replicas": replicas})


def test_name_at_max_length_is_accepted(tmp_path: Path) -> None:
    assert _load(tmp_path, app={**VALID_APP, "name": "a" * 40}).app.name == "a" * 40


def test_negative_run_as_user_is_rejected(tmp_path: Path) -> None:
    _rejects(tmp_path, "runAsUser", app={**VALID_APP, "security": {"runAsUser": -1}})


@pytest.mark.parametrize("policy", ["Always", "IfNotPresent", "Never"])
def test_image_pull_policy_accepts_kubernetes_values(tmp_path: Path, policy: str) -> None:
    assert (
        _load(tmp_path, app={**VALID_APP, "imagePullPolicy": policy}).app.imagePullPolicy == policy
    )


def test_image_pull_policy_rejects_unknown_value(tmp_path: Path) -> None:
    _rejects(tmp_path, "imagePullPolicy", app={**VALID_APP, "imagePullPolicy": "Sometimes"})


def test_metrics_port_defaults_to_app_port(tmp_path: Path) -> None:
    cfg = _load(tmp_path, app={**VALID_APP, "metricsPath": "/metrics"})
    assert cfg.app.effective_metrics_port == VALID_APP["port"]


def test_metrics_port_overrides_app_port(tmp_path: Path) -> None:
    cfg = _load(tmp_path, app={**VALID_APP, "metricsPath": "/metrics", "metricsPort": 9100})
    assert cfg.app.effective_metrics_port == 9100


# --- branch: extra edges beyond test_config.py's table ---


@pytest.mark.parametrize("branch", ["/leading-slash", "ends-with-dot.", "release/v1..2"])
def test_branch_rejects_git_ref_edges(tmp_path: Path, branch: str) -> None:
    _rejects(tmp_path, "branch", platform={**VALID_PLATFORM, "branch": branch})


def test_unknown_top_level_key_is_rejected(tmp_path: Path) -> None:
    p = tmp_path / "nexus.yaml"
    p.write_text(yaml.safe_dump({"app": VALID_APP, "platform": VALID_PLATFORM, "extra": 1}))
    with pytest.raises(NexusError):
        config.load(p)
