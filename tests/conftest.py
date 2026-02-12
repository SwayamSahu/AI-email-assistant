#!/usr/bin/env python
# tests/conftest.py
"""Pytest configuration for the email assistant tests.

This file defines test-wide setup used by the test suite:
- Adjusts `sys.path` so the project root is importable during tests.
- Adds a `--agent-module` CLI option to choose which assistant
  implementation to run (useful when testing multiple variants).
- Exposes the `agent_module_name` fixture which returns the chosen
  module name for use in tests.
"""

import pytest
import sys
from pathlib import Path

# Ensure the project root is on sys.path so tests can import project modules
project_root = str(Path(__file__).parent.parent)
if project_root not in sys.path:
    sys.path.append(project_root)


def pytest_addoption(parser):
    """Add command-line options to pytest.

    The `--agent-module` option allows running the test suite against
    different email assistant implementations (for example, the basic
    agent vs. the HITL or memory-enabled agents).
    """
    parser.addoption(
        "--agent-module",
        action="store",
        default="email_assistant_hitl_memory",
        help="Specify which email assistant module to test",
    )


@pytest.fixture(scope="session")
def agent_module_name(request):
    """Return the agent module name provided on the command line.

    Tests can use this fixture to import and instantiate the desired
    assistant implementation dynamically.
    """
    return request.config.getoption("--agent-module")