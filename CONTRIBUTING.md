# Contributing

Thanks for contributing to `codex2opencode`.

## Development Setup

Create a virtual environment and install the project in editable mode:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e .
```

If you need packaging checks locally:

```bash
python3 -m venv .venv-release
. .venv-release/bin/activate
python3 -m pip install build twine
```

## Running Tests

Run the full unit test suite:

```bash
PYTHONPATH=bridge python3 -m unittest discover -s tests -p 'test_*.py' -v
```

Run the opt-in real Opencode smoke tests:

```bash
PYTHONPATH=bridge CODEX2OPENCODE_RUN_REAL=1 python3 -m unittest tests.test_real_opencode_cli -v
```

The real-Opencode tests require local Opencode auth and spend actual Opencode usage.

## Manual Verification

Direct CLI smoke:

```bash
codex2opencode ask --prompt "Reply with ok only" --workspace "$PWD" --new
```

Diagnostic smoke:

```bash
codex2opencode doctor --workspace "$PWD"
```

Natural-language skill smoke in a fresh Codex session:

```bash
codex exec -C "$PWD" --dangerously-bypass-approvals-and-sandbox "Use the codex-to-opencode skill. Ask Opencode to reply with ok only."
```

## Skill Changes

If you change [SKILL.md](./skills/codex-to-opencode/SKILL.md):

- keep the skill thin
- do not move session logic out of the bridge
- verify at least one natural-language trigger in a fresh Codex session
- document any new trigger phrases in [README.md](./README.md)
- avoid bare alias triggers that can misfire

## Release Checklist

Before tagging a release:

1. Run the full unit test suite.
2. Run a real `codex2opencode ask` smoke test.
3. Run a real natural-language Codex skill trigger smoke test in a fresh session.
4. Build the distribution artifacts.
5. Run `twine check dist/*`.
6. Update README and release notes if trigger behavior changed.

Build artifacts:

```bash
.venv-release/bin/python -m build
.venv-release/bin/python -m twine check dist/*
```

If your system Python is Homebrew-managed and blocks direct `pip install`, use the dedicated `.venv-release` environment above instead of installing packaging tools globally.

## GitHub Actions

This repository ships with:

- `.github/workflows/test.yml`: runs unit tests and packaging checks on push and pull request
- `.github/workflows/release.yml`: builds distributions and publishes to PyPI on version tags

## PyPI Trusted Publishing

The release workflow is configured for PyPI Trusted Publishing, which is the current recommended approach for GitHub Actions based publishing.

PyPI project configuration should trust:

- owner: update for the actual GitHub owner of this repository
- repository: `codex2opencode`
- workflow: `.github/workflows/release.yml`
- environment: `pypi`

If `codex2opencode` does not yet exist on PyPI, create it with PyPI's Trusted Publishing flow for a new project and register the same repository, workflow, and environment there first.

After that is configured on PyPI, pushing a tag like `v0.1.0` will build and publish the package without a manually managed API token.

Fork checklist:

- update `pyproject.toml` project metadata if your package name, homepage, or repository URL changes
- update `.github/workflows/release.yml` environment URL if your PyPI project name changes
- configure the PyPI trusted publisher for your fork owner, repository, workflow, and `pypi` environment
- ensure your fork keeps `id-token: write` permission in the publish job
- verify that your GitHub Actions are enabled for tag pushes in the fork

## Pull Requests

- Keep changes focused.
- Include tests or a clear reason why tests are not needed.
- Call out any changes to trigger phrases, session behavior, or release steps.
