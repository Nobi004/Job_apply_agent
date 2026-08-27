"""Tests for Docker container security hardening."""
import os
import pytest


class TestDockerfileSecurity:
    """Validate Dockerfile follows security best practices."""

    @pytest.fixture(autouse=True)
    def load_dockerfile(self):
        dockerfile_path = os.path.join(os.path.dirname(__file__), "..", "Dockerfile")
        if os.path.exists(dockerfile_path):
            with open(dockerfile_path) as f:
                self.content = f.read()
        else:
            self.content = ""

    def test_has_non_root_user(self):
        assert "USER careeros" in self.content, "Dockerfile must run as non-root user"

    def test_creates_non_root_user(self):
        assert "useradd" in self.content or "adduser" in self.content, \
            "Dockerfile must create a non-root user"

    def test_has_healthcheck(self):
        assert "HEALTHCHECK" in self.content, "Dockerfile must include HEALTHCHECK"

    def test_no_expose_secrets(self):
        secret_patterns = ["SECRET", "TOKEN", "PASSWORD", "API_KEY"]
        for pattern in secret_patterns:
            assert pattern not in self.content, \
                f"Dockerfile must not expose {pattern}"

    def test_python_unbuffered(self):
        assert "PYTHONUNBUFFERED=1" in self.content, \
            "Set PYTHONUNBUFFERED=1 for proper logging"

    def test_no_cache_pip(self):
        assert "--no-cache-dir" in self.content, \
            "pip install should use --no-cache-dir"

    def test_multi_stage_build(self):
        assert self.content.count("FROM") >= 2, \
            "Dockerfile should use multi-stage build"

    def test_cleans_apt_cache(self):
        assert "rm -rf /var/lib/apt/lists" in self.content, \
            "Dockerfile should clean apt cache"

    def test_has_expose_port(self):
        assert "EXPOSE 8000" in self.content, \
            "Dockerfile should expose port 8000"

    def test_no_reload_in_prod(self):
        assert "--reload" not in self.content, \
            "Dockerfile should not use --reload in production"

    def test_limits_concurrency(self):
        assert "--limit-concurrency" in self.content or "--workers" in self.content, \
            "Dockerfile should limit concurrency/workers"


class TestDockerComposeSecurity:
    """Validate docker-compose.yml follows security best practices."""

    @pytest.fixture(autouse=True)
    def load_compose(self):
        compose_path = os.path.join(os.path.dirname(__file__), "..", "docker-compose.yml")
        if os.path.exists(compose_path):
            with open(compose_path) as f:
                self.content = f.read()
        else:
            self.content = ""

    def test_has_security_opt(self):
        assert "no-new-privileges:true" in self.content, \
            "docker-compose must set no-new-privileges"

    def test_has_cap_drop(self):
        assert "cap_drop" in self.content, \
            "docker-compose must drop capabilities"

    def test_drops_all_caps(self):
        assert "- ALL" in self.content, \
            "docker-compose should drop ALL capabilities"

    def test_has_resource_limits(self):
        assert "limits:" in self.content, \
            "docker-compose must set resource limits"

    def test_has_memory_limit(self):
        assert "memory:" in self.content, \
            "docker-compose must set memory limits"

    def test_has_cpu_limit(self):
        assert "cpus:" in self.content, \
            "docker-compose must set CPU limits"

    def test_jwt_secret_required(self):
        assert "JWT_SECRET_KEY" in self.content, \
            "docker-compose must configure JWT_SECRET_KEY"

    def test_jwt_secret_is_required(self):
        assert "${JWT_SECRET_KEY:?}" in self.content or "${JWT_SECRET_KEY:?" in self.content, \
            "JWT_SECRET_KEY should be required (not optional)"

    def test_has_tmpfs(self):
        assert "tmpfs:" in self.content, \
            "docker-compose should use tmpfs for /tmp"

    def test_telegram_token_required(self):
        assert "TELEGRAM_BOT_TOKEN" in self.content, \
            "docker-compose must configure TELEGRAM_BOT_TOKEN"

    def test_bot_depends_on_web(self):
        assert "depends_on:" in self.content, \
            "bot service should depend on web"

    def test_uses_named_volumes(self):
        assert "app-data:" in self.content, \
            "docker-compose should use named volumes for data"


class TestDockerIgnore:
    """Validate .dockerignore excludes sensitive files."""

    @pytest.fixture(autouse=True)
    def load_dockerignore(self):
        ignore_path = os.path.join(os.path.dirname(__file__), "..", ".dockerignore")
        if os.path.exists(ignore_path):
            with open(ignore_path) as f:
                self.content = f.read()
        else:
            self.content = ""

    def test_excludes_git(self):
        assert ".git" in self.content, ".dockerignore should exclude .git"

    def test_excludes_env_files(self):
        assert ".env" in self.content, ".dockerignore should exclude .env files"

    def test_excludes_data(self):
        assert "data/" in self.content, ".dockerignore should exclude data/"

    def test_excludes_tests(self):
        assert "tests/" in self.content, ".dockerignore should exclude tests/"

    def test_excludes_pycache(self):
        assert "__pycache__" in self.content, ".dockerignore should exclude __pycache__"

    def test_excludes_pytest_cache(self):
        assert ".pytest_cache" in self.content, ".dockerignore should exclude .pytest_cache"

    def test_excludes_docs(self):
        assert "docs/" in self.content or "*.md" in self.content, \
            ".dockerignore should exclude documentation"

    def test_excludes_docker_compose(self):
        assert "docker-compose" in self.content, \
            ".dockerignore should exclude docker-compose files"
