from __future__ import annotations


class UserError(Exception):
    """Expected failure caused by bad input. Exits 1 with no traceback."""


class NotInitialised(Exception):
    """Raised when a command needs the store but `setup` has not run."""
