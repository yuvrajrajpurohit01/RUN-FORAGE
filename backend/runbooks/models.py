# ---------------------------------------------------------------------------
# backend/runbooks/models.py
#
# All runbook-related Pydantic models live in schema.py at the project root.
# This file re-exports them so the rest of the runbooks package can do:
#
#   from runbooks.models import Runbook, RunbookStep
#
# instead of reaching up to the root schema.py.
# ---------------------------------------------------------------------------

from schema import Runbook, RunbookStep  # noqa: F401  (re-export)