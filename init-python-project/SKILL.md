---
name: init-python-project
description: >-
  Initializes a Python project with a project-local virtual environment and a modern
  src-layout pyproject.toml. Use this skill whenever the user wants to start, scaffold,
  bootstrap, initialize, or restructure a Python project; create or repair pyproject.toml;
  set up a .venv; make a repository installable; add packaging, entry points, or test
  tooling; or choose a project layout. Trigger even when the user says only "set up this
  project", "make it a proper package", "add a venv", or "clean up the folder structure",
  and even if they never mention pyproject.toml or src/.
version: 0.1.0
category: software_engineering
---

# Initialize a Python Project

Leave the project installable, testable, and runnable from its own virtual environment,
without imposing structure the project has not earned yet.

The short version:

1. Inspect the directory before writing.
2. Derive the distribution and import names; never assume `src/my_project`.
3. Write `pyproject.toml` with setuptools and a src layout.
4. Create `.venv` and install the project in editable mode with its dev tools.
5. Verify the import, the tests, and the console entry point if one exists.
6. Create only the files the project needs now.

## 1. Inspect the directory first

Before creating anything, check what already exists:

- `pyproject.toml`, `setup.py`, `setup.cfg`, `requirements*.txt`
- `.venv/`, `venv/`, `.python-version`, `Pipfile`, `poetry.lock`, `uv.lock`
- `src/`, the package directory, `tests/`, `.git/`

Read existing files instead of overwriting them. If a `pyproject.toml` already exists, merge
the missing sections into it and preserve the user's metadata, dependencies, and tool settings.
Scaffolding a second package beside an existing one is a different task; ask before doing it.

Why this matters: initializing on top of an existing project silently destroys working
configuration. The cheapest mistake to avoid is a clobbered dependency list.

## 2. Derive names; never hardcode them

The layout template uses placeholders on purpose. Resolve them from the user's project.

| Name | Rule | Example |
| --- | --- | --- |
| Project root | The current directory unless the user names another | `inventory-service/` |
| Distribution name | PEP 503 style: lowercase, hyphens | `inventory-service` |
| Import package | PEP 8 style: lowercase, underscores, valid identifier | `inventory_service` |
| CLI command | User-provided; do not invent one | `inventory` |
| Python floor | The chosen interpreter's `major.minor`, unless the user states a policy | `>=3.12` |

Normalize a user-supplied name rather than copying it blindly:

- `My Cool App` -> distribution `my-cool-app`, package `my_cool_app`
- A leading digit, a hyphen, or a Python keyword is invalid in an import name.

Do not assume the package is named after the directory, and do not generate
`src/my_project` or `src/src`. The package name is a decision, and it must be legal to
import.

Ask only for what cannot be inferred: distribution name, import name when ambiguous,
runtime dependencies, and whether a CLI is needed. If the user says "just set it up",
state the defaults you chose in the final report.

## 3. Use a src layout with placeholders

Create this minimum:

```text
<root>/
├── pyproject.toml
├── README.md
├── .gitignore
├── src/
│   └── <package>/
│       └── __init__.py
└── tests/
    └── test_smoke.py
```

Add these only when the project actually needs them:

```text
src/<package>/__main__.py     # a runnable module or CLI
docs/                         # real documentation, not a placeholder
.env.example                  # when configuration exists
Makefile / noxfile.py         # when the user wants task shortcuts
.pre-commit-config.yaml       # when the user wants commit hooks
```
Tests should mirror the source tree as it grows (`tests/services/test_email.py` for
`src/<package>/services/email.py`). With pytest, do not add `tests/__init__.py` unless the
project needs to import tests as a package; it changes import behavior for little benefit.

## 4. Write pyproject.toml

Use setuptools as the default backend. It is available through pip build isolation, works
with editable installs, and needs no extra tool to bootstrap the project.

```toml
[build-system]
requires = ["setuptools>=69"]
build-backend = "setuptools.build_meta"

[project]
name = "<distribution-name>"
version = "0.1.0"
description = "<one sentence>"
readme = "README.md"
requires-python = ">=<major.minor>"
dependencies = []

[project.optional-dependencies]
dev = ["pytest>=8", "pytest-cov>=5", "ruff>=0.6"]

[project.scripts]
<cli-name> = "<package>.__main__:main"

[tool.setuptools.packages.find]
where = ["src"]
include = ["<package>*"]

[tool.pytest.ini_options]
testpaths = ["tests"]

[tool.ruff]
line-length = 100
target-version = "py<major><minor>"
```

Adjust, do not cargo-cult:

- Remove `[project.scripts]` when there is no CLI. Do not invent a command name.
- Remove `readme` when no `README.md` is created; a missing referenced file breaks builds.
- `where = ["src"]` is what makes setuptools discover `src/<package>`. A bare
  `[tool.setuptools] package-dir` entry alone is incomplete for modern discovery.
- `target-version` and `requires-python` must agree. Claiming Python 3.10 support while
  running ruff with `py312` produces inconsistent advice.
- Add `mypy` or `pyright` only when the user wants type checking; add `pydantic-settings`
  only when configuration actually needs it.
- Keep dependencies in `pyproject.toml`. Do not also create `requirements.txt` unless the
  user explicitly needs one for Docker or a deployment system that cannot read pyproject.
- Use one backend. Do not mix `[tool.poetry]` metadata with `[tool.setuptools]`.

If the project will be published, add `license`, `authors`, and `project.urls` from real
values. Do not fill them with placeholders that look authoritative.

## 5. Create the virtual environment and install

Run from the project root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e ".[dev]"
```

On Windows, replace `.venv/bin/python` with `.venv\Scripts\python.exe`.

Why each choice:

- A project-local `.venv` keeps dependencies isolated and reproducible per checkout.
- `.venv/bin/python -m pip` guarantees the package goes into this interpreter. A bare
  `pip` may belong to another Python installation.
- `-e` installs an editable link to `src/`, so imports and tests use the working tree.
  Re-run the install after moving files or changing package metadata; a stale link points
  at the old path.
- `.[dev]` installs the tools declared in `pyproject.toml` instead of a second, undocumented
  `pip install pytest ruff`. The file stays the single source of truth.

If a suitable `.venv` already exists, reuse it instead of nesting a second one. If
`python3` is missing, try `python` and report which interpreter was used. Do not commit
`.venv`.

## 6. Verify before reporting success

```bash
.venv/bin/python -c "import <package>; print(<package>.__file__)"
.venv/bin/python -m pytest
.venv/bin/python -m pip check
```

- The printed path should contain `src/<package>`.
- If the import fails, the editable install is missing or stale; re-run the install before
  touching the code.
- If the project has no tests yet, write a smoke test that imports the package. Without
  one, "it works" is an assumption, not a result.
- If a CLI was created, run `<cli-name> --help` once through the venv.
- `pip check` catches dependency metadata conflicts before they surface at runtime.

Report exactly what passed. If pip could not reach the network, say so; do not present an
uninstalled environment as complete.

## 7. Write .gitignore

```text
.venv/
__pycache__/
*.py[cod]
*.egg-info/
build/
dist/
.pytest_cache/
.ruff_cache/
.coverage
htmlcov/
.env
```

Ignore `.env` because it holds secrets or machine-specific values. If the project needs
configuration, commit `.env.example` with dummy keys and no real credentials; committing
`.env` is a common leak.

## 8. Edge cases

- **Existing pyproject**: merge, never overwrite dependency lists or tool settings. Ask before
  changing the build backend.
- **Monorepo**: create the venv and `pyproject.toml` in the subproject, not at the repo root.
  Do not nest a venv inside `src/`.
- **Name collision**: if the import name matches a stdlib or installed package, ask for a
  different one. `json`, `email`, `test`, and similar names cause confusing imports.
- **No network**: `pip install` may fail while fetching setuptools or dependencies. Report the
  failure and leave the partially created files in a clearly described state.
- **No setuptools in the venv**: pip's build isolation fetches it. If isolation is disabled or
  offline, install `setuptools` into the venv first.
- **User wants Poetry, Hatch, uv, or PDM**: follow their tool, but keep the same layout rules.
  Do not generate a setuptools file and then add a second backend.

## Done checklist

- [ ] Distribution and import names are derived and legal.
- [ ] `pyproject.toml` has build system, metadata, dependencies, and `packages.find`.
- [ ] `src/<package>/__init__.py` exists; no hardcoded example package name remains.
- [ ] `.venv` exists and the project is installed editable with the dev extra.
- [ ] Import resolves to `src/<package>`.
- [ ] Tests run (or a smoke test exists and runs).
- [ ] `.gitignore` covers `.venv`, caches, build output, and `.env`.
- [ ] No `.github/`, empty architecture layers, or duplicate `requirements.txt` were added
      without a reason.
