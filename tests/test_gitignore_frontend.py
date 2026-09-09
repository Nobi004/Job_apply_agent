def test_gitignore_allowlist():
    text = open(".gitignore", encoding="utf-8").read()
    assert "!frontend/package-lock.json" in text
    assert text.count("render.yaml") == 0  # not ignored
    import subprocess
    out = subprocess.check_output(["git", "ls-files", "frontend/package-lock.json"], text=True)
    assert "frontend/package-lock.json" in out
    out2 = subprocess.check_output(["git", "ls-files", "render.yaml"], text=True)
    assert "render.yaml" in out2
