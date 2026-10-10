"""DEP-011 — AWS deploy workflow structure guards (static YAML, no network)."""

import os

import pytest
import yaml

REPO = os.path.join(os.path.dirname(__file__), "..")
AWS_WF = os.path.join(REPO, ".github", "workflows", "deploy-aws.yml")
RENDER_WF = os.path.join(REPO, ".github", "workflows", "deploy.yml")
SSM_HELPER = os.path.join(REPO, ".github", "scripts", "ssm_run.sh")


@pytest.fixture()
def wf():
    with open(AWS_WF, encoding="utf-8") as f:
        return yaml.safe_load(f)


def test_workflow_exists():
    assert os.path.exists(AWS_WF)
    assert os.path.exists(SSM_HELPER)


def test_legacy_deployment_is_manual_only(wf):
    on = wf[True] if True in wf else wf.get("on")
    assert "push" not in on
    assert "workflow_dispatch" in str(on)


def test_concurrency_no_cancel(wf):
    assert wf["concurrency"]["group"] == "aws-production"
    assert wf["concurrency"]["cancel-in-progress"] is False


def test_oidc_permissions(wf):
    assert wf["permissions"]["id-token"] == "write"


def test_safety_chain(wf):
    jobs = wf["jobs"]
    assert set(jobs) >= {"preflight", "gates", "backup", "migrate", "deploy", "verify", "notify"}
    assert "gates" in str(jobs["backup"].get("needs", ""))
    assert "backup" in str(jobs["migrate"].get("needs", ""))
    assert "migrate" in str(jobs["deploy"].get("needs", ""))
    assert "deploy" in str(jobs["verify"].get("needs", ""))
    assert "prod_checks.sh" in str(jobs["gates"])


def test_environments_pin_production_all_gated_jobs(wf):
    for name in ("gates",):
        assert wf["jobs"][name].get("environment") == "production", name


def test_images_built_on_host_before_migrate_and_up(wf):
    # No registry for MVP: host must build images or `up -d` fails on missing tags.
    # Beta stack includes frontend (Docker standalone behind proxy).
    assert "build web frontend" in str(wf["jobs"]["migrate"])
    assert "build web frontend" in str(wf["jobs"]["deploy"])
    assert "up -d web scheduler bot frontend" in str(wf["jobs"]["deploy"])


def test_single_migrator_and_health_gates(wf):
    migrate_src = str(wf["jobs"]["migrate"])
    assert "alembic upgrade head" in migrate_src
    assert "alembic current" in migrate_src
    deploy_src = str(wf["jobs"]["deploy"])
    assert "/health" in deploy_src and "/ready" in deploy_src
    verify_src = str(wf["jobs"]["verify"])
    assert "register" in verify_src and "login" in verify_src


def test_no_secrets_echoed(wf):
    import re

    src = str(wf)
    assert "echo ${{" not in src
    assert not re.search(r"echo\s+\$[A-Z_]*SECRET", src)
    assert not re.search(r"echo\s+\$[A-Z_]*TOKEN", src)
    assert not re.search(r"echo\s+\$[A-Z_]*PASSWORD", src)


def test_environments_pin_production(wf):
    for name in ("preflight", "backup", "migrate", "deploy", "verify"):
        assert wf["jobs"][name].get("environment") == "production", name


def test_render_workflow_marked_deprecated():
    with open(RENDER_WF, encoding="utf-8") as f:
        src = f.read()
    assert "DEPRECATED" in src and "deploy-aws.yml" in src
