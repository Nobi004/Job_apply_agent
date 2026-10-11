"""Behavioral guards prevent deploying to paid plans or a production database."""

import importlib.util
import json
import zipfile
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


@pytest.mark.parametrize('runtime,backend', [('PYTHON|3.11', True), ('NODE|22-lts', False)])
def test_matching_app_runtime_accepted(runtime, backend):
    deploy.validate_runtime({'linuxFxVersion': runtime}, backend=backend)


@pytest.mark.parametrize('runtime,backend', [('PYTHON|3.11', False), ('NODE|22-lts', True), ('', True), ('', False)])
def test_wrong_app_role_refused(runtime, backend):
    with pytest.raises(RuntimeError):
        deploy.validate_runtime({'linuxFxVersion': runtime}, backend=backend)


@pytest.mark.parametrize('current,approved,allowed', [
    ('', None, True),
    ('new', None, True),
    ('legacy', None, False),
    ('legacy', 'legacy', True),
    ('https://unrelated.example/webhook', 'legacy', False),
])
def test_telegram_migration_requires_recorded_previous_target(current, approved, allowed):
    telegram_spec = importlib.util.spec_from_file_location(
        'configure_telegram', Path(__file__).resolve().parents[1] / 'scripts/configure_free_telegram.py')
    telegram = importlib.util.module_from_spec(telegram_spec)
    telegram_spec.loader.exec_module(telegram)
    urls = {'legacy': telegram.LEGACY_TARGET, 'new': telegram.TARGET}
    current = urls.get(current, current)
    approved = urls.get(approved, approved)
    if allowed:
        telegram.validate_webhook(current, approved)
    else:
        with pytest.raises(RuntimeError):
            telegram.validate_webhook(current, approved)


@pytest.mark.parametrize('problem', [None, 'missing', 'wrong-release', 'environment-file'])
def test_artifact_checks_before_deployment(tmp_path, monkeypatch, problem):
    monkeypatch.setattr(deploy, 'ROOT', tmp_path)
    output = tmp_path / '.azure-deploy'
    output.mkdir()
    for name, manifest, required in (
        ('backend.zip', 'demo-release.json', 'src/api/free_demo.py'),
        ('frontend.zip', 'public/demo-release.json', 'server.js'),
    ):
        if problem == 'missing' and name == 'frontend.zip':
            continue
        with zipfile.ZipFile(output / name, 'w') as archive:
            archive.writestr(required, 'placeholder')
            archive.writestr(manifest, json.dumps({'sha': 'old' if problem == 'wrong-release' else 'test'}))
            if problem == 'environment-file':
                archive.writestr('.env.production', 'secret-placeholder')
    if problem:
        with pytest.raises(RuntimeError):
            deploy.validate_artifacts('test')
    else:
        deploy.validate_artifacts('test')


def test_only_free_release_branch_can_deploy_automatically():
    import yaml

    workflows = Path(__file__).resolve().parents[1] / '.github' / 'workflows'
    azure = yaml.safe_load((workflows / 'deploy-azure-demo.yml').read_text(encoding='utf-8'))
    triggers = azure.get('on', azure.get(True))
    for event in ('push', 'pull_request'):
        assert set(triggers[event]['branches']) == {'main', 'codex/azure-free-demo'}
    queue = azure['concurrency']['group']
    assert "github.ref == 'refs/heads/codex/azure-free-demo'" in queue
    assert "'production' || github.ref" in queue
    condition = azure['jobs']['deploy']['if']
    assert "github.ref == 'refs/heads/codex/azure-free-demo'" in condition
    assert "github.event_name != 'pull_request'" in condition
    for filename in ('deploy.yml', 'deploy-aws.yml', 'ci.yml'):
        workflow = yaml.safe_load((workflows / filename).read_text(encoding='utf-8'))
        events = workflow.get('on', workflow.get(True))
        assert set(events) == {'workflow_dispatch'}


def test_deployment_targets_current_frontend_and_restarts_runtime(monkeypatch):
    calls = []
    monkeypatch.setattr(deploy, 'validate_artifacts', lambda release: None)
    monkeypatch.setattr(deploy, 'verify', lambda release: calls.append(('verify', release)))
    def fake_az(*args):
        calls.append(args)
        if args[:2] == ('webapp', 'show'):
            return {'httpsOnly': True, 'serverFarmId': 'free-plan'}
        if args[:2] == ('appservice', 'plan'):
            return {'sku': {'name': 'F1'}}
        if 'appsettings' in args:
            return [{'name': key, 'value': value} for key, value in SAFE.items()]
        if args[:3] == ('webapp', 'config', 'show'):
            return {'linuxFxVersion': 'PYTHON|3.11' if args[-1] == deploy.BACKEND else 'NODE|22-lts'}
        return {}
    monkeypatch.setattr(deploy, 'az', fake_az)
    monkeypatch.setattr('sys.argv', ['deploy', '--release', 'test'])
    deploy.main()
    mutations = [call for call in calls if call[:2] in [('webapp', 'deploy'), ('webapp', 'restart')]]
    assert [(call[1], call[call.index('-n') + 1]) for call in mutations] == [
        ('deploy', 'careeros-api-nobi'), ('restart', 'careeros-api-nobi'),
        ('deploy', 'careeros-app'), ('restart', 'careeros-app'),
    ]
    assert deploy.UI == 'https://careeros-app.azurewebsites.net'
    assert calls[-1] == ('verify', 'test')
