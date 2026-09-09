import yaml


def test_render_yaml_has_required_env_and_start():
    with open("render.yaml") as f:
        cfg = yaml.safe_load(f)
    svc = cfg["services"][0]
    assert svc["buildCommand"] == "pip install -r requirements.txt"
    assert svc["startCommand"].startswith("alembic upgrade head && uvicorn src.api.main:app")
    assert "--workers 1" in svc["startCommand"]
    assert "--workers 4" not in svc["startCommand"]
    # Render uses `key` historically, plan uses `name`; accept either for compatibility
    env_names = {e.get("name") or e.get("key") for e in svc["envVars"]}
    assert "JWT_SECRET_KEY" in env_names
    assert "ENVIRONMENT" in env_names
    assert svc.get("healthCheckPath") == "/health"
