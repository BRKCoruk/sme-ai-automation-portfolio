"""Smoke test to verify Phase 1 core dependencies import cleanly."""

import importlib

import pytest


@pytest.mark.parametrize(
    "module_name",
    [
        "openai",
        "pydantic",
        "pypdf",
        "reportlab",
        "openpyxl",
        "dotenv",
        "fastapi",
        "uvicorn",
    ],
)
def test_core_dependencies_importable(module_name: str) -> None:
    module = importlib.import_module(module_name)
    assert module is not None
