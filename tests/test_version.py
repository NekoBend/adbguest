"""The version is written in pyproject.toml, the package and the README, and the
distribution holds the package alone: no program and no dependency."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import adbguest

ROOT = Path(__file__).resolve().parent.parent
PYPROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def test_the_package_version_matches_pyproject() -> None:
    assert adbguest.__version__ == PYPROJECT["project"]["version"]


def test_the_readme_names_the_version() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    named = re.findall(r"\bversion (\d[0-9A-Za-z.+]*[0-9A-Za-z])", readme)
    assert named
    assert set(named) == {adbguest.__version__}


def test_the_package_tested_is_the_package_built() -> None:
    built = PYPROJECT["tool"]["uv"]["build-backend"]["module-name"]
    assert built == adbguest.__name__
    # The source of this checkout, and not an installed copy of the package.
    assert Path(adbguest.__file__).resolve().parent == ROOT / "src" / built


def test_the_distribution_has_no_dependency_and_no_program() -> None:
    project = PYPROJECT["project"]
    assert project["dependencies"] == []
    for table in ("optional-dependencies", "scripts", "gui-scripts", "entry-points"):
        assert table not in project
