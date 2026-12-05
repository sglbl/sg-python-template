# Python Architecture & Coding Guidelines

## 1. Application Mode (Not Package Mode)
- The codebase follows **application mode**: `src/` is a flat folder of application modules, NOT an installable package.
- **NO `[build-system]`** or **`[project.scripts]`** in `pyproject.toml`.
- Dependencies are declared in `[project].dependencies` and dev tools in `[dependency-groups].dev`.
- Run commands using `python -m src.main` or `./run` (do NOT create console script entry points or `requirements.txt`).

## 2. Namespace Packages & Layout
- **No `__init__.py` files anywhere** in `src/` or its subdirectories (`domain/`, `application/`, `infra/`, `presentation/`). Python 3.3+ namespace packages are strictly used.
- Version string lives at **`src/version.py`** (`__version__ = "..."`), NOT `src/__version__.py` (due to Python 3.12+ namespace package rules).

## 3. Import & Typing Rules
- All internal imports MUST use explicit **`src.X`** prefix (e.g., `from src.application.exporter import Exporter`).
- **Do NOT use `from __future__ import annotations`**. If a forward reference is needed, quote the annotation as a string (e.g., `def load(...) -> "RunState":` or `-> "MetadataCatalog | None":`).
- Main entry points (`src/main.py`) must support both `python -m src.main` and `python src/main.py` by dynamically adding project root to `sys.path`:
  ```python
  _PROJECT_ROOT = Path(__file__).resolve().parent.parent
  if str(_PROJECT_ROOT) not in sys.path:
      sys.path.insert(0, str(_PROJECT_ROOT))
  ```
  *(Do NOT use try/except + os.system re-spawning as a workaround).*
- Use `typing.Protocol` for repository and adapter interfaces, and have concrete infrastructure classes explicitly inherit from them to ensure compile-time check at definition site.

## 4. Settings Field Naming
- Field names in `pydantic_settings.BaseSettings` MUST be **UPPERCASE** to match env vars and `.env` keys directly (e.g., `PROM_URL`, `DB_HOST`, `OUT_DIR`, `MLFLOW_TRACKING_URI`).
- CLI flag names stay lowercase (e.g., `--llm`, `--embedding`, `--host`).

## 5. Logging Standard (Loguru)
- Do NOT use printf-style formatting in Loguru calls (e.g., `logger.debug("Var: %s", var)`).
- ALWAYS use f-strings or Loguru format syntax:
  - `logger.debug(f"Var: {var}")`
  - `logger.debug("Var: {}", var)`

## 6. Code Comments Preservation
- **NEVER, EVER remove or delete existing comments** or docstrings in code when modifying, refactoring, or updating files. All existing developer comments must be strictly preserved intact.

## 7. Shell & Tooling Best Practices
- **macOS `sed` is BSD**: Prefer Python or direct file edit tools over shell `sed` with `\b`.
- Check `pwd` before running filesystem mutation commands (`mv`, `rm`, `mkdir`).
- `uv run` is redundant when `.venv` is active; execute `pytest`, `mypy`, or `python` directly.

## 8. Markdown Rendering (VS Code)
- Use bash code block instead of plain code block for bash commands or unix/linux terminal related commands for better color rendering.
