import importlib

import pytest


@pytest.mark.parametrize("package", ["ingest", "resolve", "eval"])
def test_package_imports(package: str) -> None:
    assert importlib.import_module(package) is not None
