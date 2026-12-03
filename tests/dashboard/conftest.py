"""Quiet the exit of the embedded PostgreSQL in tests (spec 018).

pgserver registers an atexit handler that logs after pytest has closed its output stream, which
prints a "Logging error" traceback per server that was still alive at exit and buries the summary.
"""

import logging

import pytest


@pytest.fixture(scope="session", autouse=True)
def _quiet_pgserver_exit_logging():
    yield
    logging.getLogger("pgserver").disabled = True
    logging.getLogger("pgserver.postgres_server").disabled = True
    logging.raiseExceptions = False
