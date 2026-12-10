"""DEP-006 — production compose overlay invariants (no docker daemon needed)."""

import os

import pytest
import yaml

REPO = os.path.join(os.path.dirname(__file__), "..")
BASE = os.path.join(REPO, "docker-compose.yml")
PROD = os.path.join(REPO, "docker-compose.prod.yml")


@pytest.fixture()
def base_cfg():
    with open(BASE) as f:
        return yaml.safe_load(f)


@pytest.fixture()
def prod_cfg():
    with open(PROD) as f:
        return yaml.safe_load(f)


def test_prod_overlay_exists():
    assert os.path.exists(PROD), "docker-compose.prod.yml must exist"


def test_prod_keeps_frontend_for_beta(prod_cfg):
    # Beta serves the Docker standalone frontend behind Cloudflare proxy
    # (Workers blocked: Next 14.2 vs adapter 1.x + CVE-2025-6087 in 0.x).
    # After the Next 15 + Workers migration, frontend must be profile-gated out.
    fe = prod_cfg.get("services", {}).get("frontend", {})
    assert "frontend-local" not in fe.get("profiles", []), (
        "beta keeps frontend on host; gate it out only after Workers migration"
    )


def test_prod_keeps_backend_services(prod_cfg, base_cfg):
    for svc in ("web", "postgres", "redis", "scheduler", "bot"):
        assert svc in base_cfg["services"], f"base compose missing {svc}"


def test_singleton_labels(prod_cfg):
    for svc in ("scheduler", "bot"):
        labels = prod_cfg["services"][svc].get("labels", [])
        assert any("singleton" in str(x) for x in labels), f"{svc} must carry singleton label"
        replicas = prod_cfg["services"][svc].get("deploy", {}).get("replicas", 1)
        assert replicas == 1, f"{svc} replicas must be 1"


def test_no_replicas_above_one(prod_cfg):
    for name, svc in prod_cfg["services"].items():
        replicas = (svc.get("deploy") or {}).get("replicas", 1)
        assert replicas == 1, f"{name}: replicas must be 1, got {replicas}"


def test_web_loopback_bound(prod_cfg):
    ports = prod_cfg["services"]["web"].get("ports", [])
    assert any("127.0.0.1:8000:8000" in str(p) for p in ports), (
        "web must bind loopback only in prod (host Caddy fronts :443)"
    )


def _all_entries_loopback(ports):
    return bool(ports) and all("127.0.0.1" in str(p) for p in ports)


def test_base_publishes_no_host_ports(base_cfg):
    # Compose overlays MERGE port lists (append, never replace): any binding
    # in the base file leaks into prod/staging. The base must publish
    # nothing; each environment overlay owns its bindings explicitly.
    for svc in ("web", "frontend"):
        assert base_cfg["services"][svc].get("ports", []) == [], (
            f"base {svc} must not publish host ports (leaks into prod/staging overlays)"
        )


def test_prod_overlay_ports_all_loopback(prod_cfg):
    ports = prod_cfg["services"]["web"].get("ports", [])
    assert _all_entries_loopback(ports), f"every prod web binding must be loopback: {ports}"


def test_prod_requires_explicit_env(prod_cfg):
    web_env = prod_cfg["services"]["web"].get("environment", [])
    blob = "\n".join(str(x) for x in web_env)
    for var in ("CORS_ORIGINS", "FRONTEND_URL", "LLM_PROVIDER"):
        assert var in blob and ":?" in blob, f"{var} must be required (no silent default)"
    assert "localhost:3000" not in blob, "prod overlay must not bake localhost CORS"
    assert "localhost:8000" not in blob, "prod overlay must not bake localhost API"


# ── Pipra Host overlay (docker-compose.pipra.yml, Option A) ─────────────────
PIPRA = os.path.join(REPO, "docker-compose.pipra.yml")


@pytest.fixture()
def pipra_cfg():
    with open(PIPRA) as f:
        return yaml.safe_load(f)


def test_pipra_overlay_exists():
    assert os.path.exists(PIPRA), "docker-compose.pipra.yml must exist"


def test_pipra_web_binds_loopback_8010(pipra_cfg):
    ports = pipra_cfg["services"]["web"].get("ports", [])
    assert ports == ["127.0.0.1:8010:8000"], f"pipra web must bind 127.0.0.1:8010: {ports}"


def test_pipra_frontend_profile_gated_out(pipra_cfg):
    fe = pipra_cfg["services"]["frontend"]
    assert "frontend-local" in fe.get("profiles", []), "frontend must be profile-gated on Pipra"


def test_pipra_required_env_guards(pipra_cfg):
    web_env = "\n".join(str(x) for x in pipra_cfg["services"]["web"]["environment"])
    for var in ("CORS_ORIGINS", "FRONTEND_URL", "LLM_PROVIDER"):
        assert f"{var}=${{{var}:?" in web_env, f"{var} must use a :? guard on Pipra"


def test_pipra_only_web_runs_migrations(pipra_cfg):
    web_env = pipra_cfg["services"]["web"]["environment"]
    assert "RUN_MIGRATIONS=true" in web_env
    for svc in ("bot", "scheduler"):
        assert f"RUN_MIGRATIONS=false" in pipra_cfg["services"][svc]["environment"], (
            f"{svc} must not run migrations (alembic race)"
        )


def test_pipra_passes_local_storage_flag_to_all_services(pipra_cfg):
    for svc in ("web", "bot", "scheduler"):
        env = "\n".join(str(x) for x in pipra_cfg["services"][svc]["environment"])
        assert "ALLOW_LOCAL_STORAGE=" in env, f"{svc} must receive ALLOW_LOCAL_STORAGE"


def test_pipra_singleton_labels(pipra_cfg):
    for svc in ("bot", "scheduler"):
        labels = pipra_cfg["services"][svc].get("labels", [])
        assert any("singleton" in str(x) for x in labels), f"{svc} must carry singleton label"
