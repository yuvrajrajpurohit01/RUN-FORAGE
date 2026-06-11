# backend/ingestion/__init__.py
# Makes ingestion a proper Python package.
# Expose the two things the rest of the pipeline will import from here.

from backend.ingestion.loader import load_incidents_from_file, load_all_incidents
from backend.ingestion.schema import Incident