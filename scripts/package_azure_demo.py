"""Package only source/assets needed by the Azure F1 demo; never .env or user data."""

import json
import argparse
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / ".azure-deploy"
OUTPUT.mkdir(exist_ok=True)
parser = argparse.ArgumentParser()
parser.add_argument('--backend-only', action='store_true')
parser.add_argument('--release', default='local')
args = parser.parse_args()
release = json.dumps({'sha': args.release})

with zipfile.ZipFile(OUTPUT / "backend.zip", "w", zipfile.ZIP_DEFLATED) as archive:
    for path in (ROOT / "src").rglob("*.py"):
        archive.write(path, path.relative_to(ROOT).as_posix())
    archive.write(ROOT / "requirements-demo.txt", "requirements.txt")
    archive.writestr('demo-release.json', release)

if args.backend_only:
    print(f"backend.zip: {(OUTPUT / 'backend.zip').stat().st_size:,} bytes")
    raise SystemExit(0)

standalone = ROOT / "frontend/.next/standalone"
if not (standalone / "server.js").exists():
    raise RuntimeError("Build frontend first; standalone/server.js is missing")
with zipfile.ZipFile(OUTPUT / "frontend.zip", "w", zipfile.ZIP_DEFLATED) as archive:
    for path in standalone.rglob("*"):
        if path.is_file() and not path.name.startswith('.env') and path != standalone / "package.json":
            archive.write(path, path.relative_to(standalone).as_posix())
    for folder, prefix in ((ROOT / "frontend/.next/static", ".next/static"), (ROOT / "frontend/public", "public")):
        for path in folder.rglob("*"):
            if path.is_file():
                archive.write(path, prefix + "/" + path.relative_to(folder).as_posix())
    # Azure runs the already-built standalone server; no remote npm build.
    archive.writestr("package.json", json.dumps({"name": "careeros-free-demo", "private": True, "scripts": {"start": "node server.js"}}))
    archive.writestr('public/demo-release.json', release)

for name in ("backend.zip", "frontend.zip"):
    print(f"{name}: {(OUTPUT / name).stat().st_size:,} bytes")
