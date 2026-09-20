"""DEP-010 — secrets wiring guards (no network, no secret values)."""

import json
import os

REPO = os.path.join(os.path.dirname(__file__), "..")


def _policy():
    with open(os.path.join(REPO, "docs", "deployment", "ssm-iam-policy.json")) as f:
        return json.load(f)


def test_policy_reads_only_own_prefixes():
    stmts = {s["Sid"]: s for s in _policy()["Statement"]}
    allow = stmts["ReadOwnPrefixOnly"]
    assert allow["Effect"] == "Allow"
    resources = allow["Resource"]
    assert resources, "must scope reads to own prefixes"
    for r in resources:
        assert "/careeros/" in r, f"overbroad resource: {r}"
        assert r.rstrip("*").rstrip("/") != "arn:aws:ssm:*:*:parameter", "must not allow all params"


def test_policy_denies_writes():
    stmts = {s["Sid"]: s for s in _policy()["Statement"]}
    deny = stmts["NoWriteNoAdmin"]
    assert deny["Effect"] == "Deny"
    blob = " ".join(deny["Action"])
    assert "PutParameter" in blob and "DeleteParameter" in blob


def test_policy_decrypt_scoped_to_ssm():
    stmts = {s["Sid"]: s for s in _policy()["Statement"]}
    dec = stmts["DecryptOwnKeysOnly"]
    assert dec["Action"] == ["kms:Decrypt"]
    cond = dec.get("Condition", {}).get("StringEquals", {})
    assert any("ssm" in str(v) for v in cond.values()), "decrypt must be ViaService-scoped to SSM"


def test_deny_does_not_shadow_decrypt_allow():
    """Explicit Deny wins in IAM — it must not cover kms:Decrypt."""
    stmts = {s["Sid"]: s for s in _policy()["Statement"]}
    deny_actions = stmts["NoWriteNoAdmin"]["Action"]
    assert "kms:*" not in deny_actions
    assert "kms:Decrypt" not in deny_actions


def test_env_example_has_no_secret_values():
    with open(os.path.join(REPO, ".env.example")) as f:
        content = f.read()
    assert "R2_SECRET_ACCESS_KEY=\n" in content or "R2_SECRET_ACCESS_KEY=" in content
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        # Whole-word credential keys only (substrings hit LLM_MAX_TOKENS etc).
        parts = set(key.split("_"))
        if parts & {"SECRET", "PASSWORD"} or key.endswith(("_TOKEN", "_API_KEY", "_CHAT_ID", "SECRET_KEY")):
            v = val.strip()
            assert v == "" or v.startswith(("change_me", "your-")), f"{key} looks committed with a real value"


def test_fetch_script_never_prints_values():
    with open(os.path.join(REPO, "scripts", "fetch_ssm_params.sh")) as f:
        src = f.read()
    assert "--dry-run" in src
    # dry-run path must query names only
    assert "Parameters[].Name" in src
    assert "echo ${value}" not in src and 'echo "$value"' not in src and "echo $value" not in src
