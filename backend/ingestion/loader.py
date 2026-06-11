# backend/ingestion/loader.py
#
# Responsible for:
#   - Reading incident JSON files from disk (or a folder of files)
#   - Validating each incident against the Incident schema
#   - Returning a clean list of Incident objects for the rest of the pipeline
#
# Usage:
#   from backend.ingestion.loader import load_incidents_from_file, load_all_incidents
#
#   incidents = load_incidents_from_file("backend/data/sample_incidents/db_incidents.json")
#   all_incidents = load_all_incidents("backend/data/sample_incidents/")

import json
import os
from pathlib import Path
from typing import Union

from pydantic import ValidationError

from backend.ingestion.schema import Incident


def load_incidents_from_file(filepath: Union[str, Path]) -> list[Incident]:
    """
    Load and validate all incidents from a single JSON file.

    The file must contain a JSON array of incident objects.
    Any incident that fails validation is skipped with a warning.

    Args:
        filepath: Path to the JSON file.

    Returns:
        List of validated Incident objects.
    """
    filepath = Path(filepath)

    if not filepath.exists():
        raise FileNotFoundError(f"Incident file not found: {filepath}")

    if not filepath.suffix == ".json":
        raise ValueError(f"Expected a .json file, got: {filepath.suffix}")

    with open(filepath, "r", encoding="utf-8") as f:
        raw_data = json.load(f)

    if not isinstance(raw_data, list):
        raise ValueError(f"Expected a JSON array in {filepath}, got {type(raw_data).__name__}")

    incidents = []

    for i, raw_incident in enumerate(raw_data):
        try:
            incident = Incident(**raw_incident)
            incidents.append(incident)
        except ValidationError as e:
            # Don't crash the whole pipeline for one bad record — just warn and skip
            print(f"[loader] WARNING: Skipping incident {i} in {filepath.name} — validation failed:\n{e}")

    print(f"[loader] Loaded {len(incidents)} valid incidents from {filepath.name}")
    return incidents


def load_all_incidents(folder_path: Union[str, Path]) -> list[Incident]:
    """
    Load and validate all incidents from every .json file in a folder.

    Useful for ingesting all sample data at once — db, deploy, auth, etc.

    Args:
        folder_path: Path to the folder containing incident JSON files.

    Returns:
        Combined list of validated Incident objects from all files.
    """
    folder_path = Path(folder_path)

    if not folder_path.exists():
        raise FileNotFoundError(f"Incident folder not found: {folder_path}")

    json_files = sorted(folder_path.glob("*.json"))

    if not json_files:
        print(f"[loader] WARNING: No .json files found in {folder_path}")
        return []

    all_incidents = []

    for json_file in json_files:
        file_incidents = load_incidents_from_file(json_file)
        all_incidents.extend(file_incidents)

    print(f"[loader] Total: {len(all_incidents)} incidents loaded from {len(json_files)} file(s)")
    return all_incidents