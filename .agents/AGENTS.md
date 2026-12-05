# Project Architecture & Agent Guidelines

## 1. Modular Rules & Architecture Standards
All language and stack-specific rules are defined in the `rules/` directory:
- Python Architecture & Standards: [rules/PYTHON.md](./rules/PYTHON.md)
- Docker & Infrastructure Standards: [rules/DOCKER.md](./rules/DOCKER.md)

## 2. Universal Developer Rules

### Code Comments Preservation
- **Never delete existing comments** or docstrings in code when modifying, refactoring, or updating files. All existing developer comments must be strictly preserved intact.

### Shell & Tooling Best Practices
- **Never Run VCS & Data Versioning Commands Autonomously**: Never execute `git add`, `git commit`, `git rm`, `dvc add`, `dvc commit`, or `dvc push` autonomously. Always present the commands to the user and instruct the user to run them.
- **Never Run Long-Running Commands**: Never execute long-running commands such as `docker compose build`, `docker build`, or long training runs autonomously. Always suggest the command and instruct the user to run it.
- **macOS `sed` is BSD**: Prefer Python or direct file edit tools over shell `sed` with `\b`.
- Check `pwd` before running filesystem mutation commands (`mv`, `rm`, `mkdir`).
- `uv run` is redundant when `.venv` is active; execute `pytest`, `mypy`, or `python` directly.

### Markdown Rendering (VS Code)
- Use bash code block instead of plain code block for bash commands or unix/linux terminal related commands for better color rendering.
- Use relative path instead of absolute path for files, folders, and commands.
