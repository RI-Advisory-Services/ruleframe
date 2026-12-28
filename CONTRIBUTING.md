# Contributing

## Local Setup

```bash
python3.15 -m venv .venv
source .venv/bin/activate
.venv/bin/python -m pip install -e ".[dev]"
```

For notebook development, install `".[dev,jupyter]"` instead. Use this repository's
`.venv` rather than a base interpreter or another project's environment.

## Common Commands

```bash
.venv/bin/python -m pytest
.venv/bin/python -W default::DeprecationWarning -m pytest --cov=ruleframe --cov-report=term-missing
.venv/bin/python -m ruff check .
.venv/bin/python -m ruff format --check .
.venv/bin/python -m mypy src
.venv/bin/python -m build
```

## Compatibility Testing

Use Python 3.15 with pandas 3 for local iteration. GitHub Actions runs the full suite
in each of these environments:

| Python | pandas | Purpose |
| --- | --- | --- |
| 3.10 | 2.0.0, with NumPy below 2 | Minimum Python and pandas |
| 3.10, 3.11 | Latest 2.x | Continued pandas 2 support |
| 3.11 | 3.0.0 | Minimum Python and pandas 3 |
| 3.12 | Latest 3.x, with PyArrow | Both Python and Arrow string storage |
| 3.13, 3.14 | Latest 3.x | Intermediate Python versions |
| 3.15 | 3.0.6 and latest 3.x | Minimum compatible pandas and target application runtime |

Jobs without PyArrow exercise pandas' default string storage without that optional dependency.
The backend-specific Arrow tests are skipped locally unless PyArrow is installed.
The latest Python 3.15 job also builds the distributions, installs the wheel, and reruns
the suite. Lint and type checking run with pandas 2 and 3 and matching stub majors.

Python 3.10 remains the minimum supported runtime; adding 3.15 does not permit newer-only
syntax or APIs. Additional local version combinations require separate environments and
their corresponding Python interpreters; let CI cover them unless a failure needs reproduction.

## Release Flow (Planned)

1. Ensure tests pass on CI.
2. Build package artifacts.
3. Publish to TestPyPI.
4. Validate install from TestPyPI.
5. Tag release and publish to PyPI.
