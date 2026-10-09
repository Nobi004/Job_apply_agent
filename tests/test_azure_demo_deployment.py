"""Behavioral guards prevent deploying to paid plans or a production database."""

import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('deploy_demo', Path(__file__).resolve().parents[1] / 'scripts/azure_demo_cicd.py')
deploy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deploy)

SAFE = {'FREE_DEMO': 'true', 'BILLING_ENABLED': 'false', 'DATABASE_URL': 'sqlite:////home/careeros-demo/demo.db'}


def test_free_plan_accepted():
    deploy.validate({'httpsOnly': True}, {'sku': {'name': 'F1'}}, SAFE, backend=True)


@pytest.mark.parametrize('sku', ['B1', 'S1', 'P1v3', None])
def test_paid_or_unknown_plan_refused(sku):
    with pytest.raises(RuntimeError):
        deploy.validate({'httpsOnly': True}, {'sku': {'name': sku}}, SAFE, backend=True)


@pytest.mark.parametrize('key,value', [('FREE_DEMO', 'false'), ('BILLING_ENABLED', 'true'), ('DATABASE_URL', 'postgresql://production')])
def test_unsafe_runtime_refused(key, value):
    with pytest.raises(RuntimeError):
        deploy.validate({'httpsOnly': True}, {'sku': {'name': 'F1'}}, {**SAFE, key: value}, backend=True)


def test_http_refused():
    with pytest.raises(RuntimeError):
        deploy.validate({'httpsOnly': False}, {'sku': {'name': 'F1'}}, SAFE)
