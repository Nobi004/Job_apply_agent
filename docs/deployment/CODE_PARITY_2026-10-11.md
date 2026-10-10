# Azure / GitHub code comparison — October 11, 2026

This records the comparison before repository synchronization. The subsequent
repository update aligns main and the Azure branch while preserving their histories.
The recorded live release remains the evidence for the comparison below.

Repository: https://github.com/Nobi004/Job_apply_agent
Default GitHub branch: main. Current Azure deployment source branch: codex/azure-free-demo.

## Verdict

The active deployed application matches its successful GitHub release artifact and the application code on the Azure branch. It does not match GitHub main, and the deployment directory is not an exact clean copy of the release artifact because old frontend files remain.

| Location | Revision | Difference |
| --- | --- | --- |
| Live backend | 05d8df89a7b92ef54f04ca20e149b67267d5c88d | Successful release |
| Live frontend | 05d8df89a7b92ef54f04ca20e149b67267d5c88d | Same release |
| GitHub codex/azure-free-demo | a9ee5c1c49fb9f775302e8df8d9bad4e0b5c902a | One subsequent documentation/test-only commit |
| Local tracked checkout | a9ee5c1c49fb9f775302e8df8d9bad4e0b5c902a | Matches the Azure branch |
| GitHub main | 7cee0f0b22f038925a9bca210a49f385418f38f8 | Different codebase; not currently deployed |

## File-level verification

Downloaded the artifact from successful workflow https://github.com/Nobi004/Job_apply_agent/actions/runs/37980847952 . Compared files by SHA-256 using read-only authenticated Azure SCM access. No credentials were displayed, files deleted, configuration changed or deployments triggered.

- Backend artifact: all 245 Python source files plus requirements match Git content at the deployed SHA (246 files total).
- Azure backend Oryx output.tar.zst: all 246 source/requirements files match the artifact, with no differing, missing or extra source files. Embedded release manifest matches the public live release SHA.
- Frontend: all 250 non-dependency artifact files match the live deployment. This includes compiled server/static files, public assets, server.js, package.json and build ID.
- Frontend dependencies: all 1,662 bundled dependency files match Azure's node_modules.tar.gz.
- Total expected frontend files verified: 1,912. No expected file differs or is missing when Azure's compressed dependencies are accounted for.
- Extra frontend build files: 55 (2 server chunks and 53 static files) from previous deployments, absent from the current artifact. Current expected files and manifests all match, but the on-disk directory is not clean parity. A future cleanup-aware deployment should remove obsolete build artifacts safely.
- Additional Azure files hostingstart.html and oryx-manifest.toml, and compressed dependency packaging, are platform/runtime differences rather than repository application-source changes.

## Azure branch versus live release

Only two files changed after the deployed release:

- docs/deployment/FREE_FEATURE_VERIFICATION.md: 27 added lines.
- tests/test_free_personal_features.py: 5 added regression assertions.

The commit includes [skip ci], so no application redeployment was required. There are no application, dependency, configuration, packaging-script or workflow differences between these revisions.

## main versus live release

774 tracked files differ: 727 files present in the deployed revision are absent from main, 42 files are modified, and 5 are present only in main. These counts include historical data and documentation, not only application code.

Key groups: 241 src files, 65 frontend files, 123 test files and 224 historical data files differ. main lacks the current Next.js frontend, src/api/free_demo.py, src/api/free_features.py and .github/workflows/deploy-azure-demo.yml, along with numerous API, database, resume and deployment components.

The branches have diverged: 10 commits only on main and 331 only on the Azure branch. Changes pushed to main do not deploy this Azure app; the Azure workflow's push trigger targets codex/azure-free-demo. Do not replace or merge branches blindly.

Complete per-file main comparison: .azure-deploy/parity-2026-10-11/github-main-diff.txt.
Machine-readable live comparisons and downloaded artifacts are under the same ignored audit directory.

## Local and intentional exclusions

At the start of this comparison, the only non-ignored untracked workspace file was docs/deployment/MANUAL_AUDIT_2026-10-11.md, the local audit report. This comparison creates this additional report. Neither changes running application code.

The deployment intentionally packages runtime source/build output, not the complete Git repository: tests, documentation, Git metadata, local .env files and local user data are excluded. Azure settings/secrets and persistent SQLite/resume data are environment/runtime state rather than Git-tracked code; secret-value and user-data equality were not compared.
