import argparse
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


# =============================================================================
# 1. Custom CLI Options (edit this list when adopting for a new project)
#    All options here are automatically registered with pytest, shown in
#    `pytest --get-help`, and exposed on the `args` fixture.
# =============================================================================
CUSTOM_OPTIONS = [
    # Add a command line option to control DB setup (to use only with test_db.py)
    (("--with-db",), {"action": "store_true", "default": False, "help": "Run tests with DB setup"}),
    (("--access",), {"action": "store", "default": "local", "choices": ["local", "remote"], "help": "Api access method."}),
    (("--model",), {"action": "store", "default": "llama3.1", "choices": ["llama3.1", "gpt4"], "help": "Model mode to run."}),
    (("--input_path",), {"action": "store", "default": "./data/raw/", "help": "Input folder path with raw data."}),
    (("--output_file",), {"action": "store", "default": None, "help": "Output file name with results."}),
]


def _option_dest(flags: tuple[str, ...], kwargs: dict) -> str:
    """Resolve the argparse/pytest destination attribute name for an option."""
    if "dest" in kwargs:
        return kwargs["dest"]
    primary = next((f for f in flags if f.startswith("--")), flags[0])
    return primary.lstrip("-").replace("-", "_")


# =============================================================================
# 2. Pytest CLI Hooks & `args` Fixture (reusable boilerplate)
# =============================================================================
def pytest_addoption(parser: pytest.Parser) -> None:
    """Add custom CLI parameters to the pytest command"""

    # Create a parameter group for user defined custom options
    p_group = parser.getgroup("custom", "Custom options")
    for flags, kwargs in CUSTOM_OPTIONS:
        p_group.addoption(*flags, **kwargs)

    parser.addoption("--get-help", action="store_true", help="Show custom options")


def pytest_configure(config: pytest.Config) -> None:
    if config.getoption("--get-help"):
        ap = argparse.ArgumentParser(
            prog="pytest",
            add_help=False,
            formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        )
        group = ap.add_argument_group("Custom options")
        for flags, kwargs in CUSTOM_OPTIONS:
            group.add_argument(*flags, **kwargs)
        print("\n" + ap.format_help())
        pytest.exit("User-defined options are shown above.", returncode=0)


# Define a fixture for the arguments
@pytest.fixture
def args(pytestconfig: pytest.Config) -> argparse.Namespace:
    return argparse.Namespace(
        **{
            dest: pytestconfig.getoption(dest)
            for flags, kwargs in CUSTOM_OPTIONS
            for dest in (_option_dest(flags, kwargs),)
        }
    )


# =============================================================================
# 3. Optional Project Fixtures & Parametrization
# =============================================================================
@pytest.fixture(scope="session", autouse=True)
async def init_test_db_once(request: pytest.FixtureRequest):
    """
    Run once before db tests to initialize test DB schema/tables.
    """
    if not request.config.getoption("--with-db"):
        return
    # Lazy import so projects without Postgres/DB dependencies can still run pytest
    from src.infra.postgres.database_async import create_tables, init_db

    await init_db()
    await create_tables(drop_first=True)


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    if "question" in metafunc.fixturenames:
        # Get the path to examples.txt file
        examples_file_path = Path(metafunc.config.getoption("--input_path")) / "example.txt"
        # Ensure the file exists
        if examples_file_path.exists():
            lines = [line.strip() for line in examples_file_path.read_text().splitlines() if line.strip()]
            # Parametrize the test with the lines
            metafunc.parametrize("question", lines)
        else:
            raise FileNotFoundError(f"File not found at {examples_file_path}")
