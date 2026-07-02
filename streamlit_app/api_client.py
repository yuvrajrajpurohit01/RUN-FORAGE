"""
api_client.py
All HTTP calls to the RunForge FastAPI backend go through this module.
"""
import requests
BASE_URL = "http://localhost:8000"
TIMEOUT = 60
def _get(path: str) -> dict:
    try:
        r = requests.get(f"{BASE_URL}{path}", timeout=TIMEOUT)
        r.raise_for_status()
        return {"ok": True, "data": r.json()}
    except requests.ConnectionError:
        return {"ok": False, "error": "Cannot reach backend. Is the FastAPI server running?"}
    except requests.HTTPError as e:
        return {"ok": False, "error": f"Server error {e.response.status_code}: {e.response.text}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}
def _post(path: str, payload: dict) -> dict:
    try:
        r = requests.post(f"{BASE_URL}{path}", json=payload, timeout=TIMEOUT)
        r.raise_for_status()
        return {"ok": True, "data": r.json()}
    except requests.ConnectionError:
        return {"ok": False, "error": "Cannot reach backend. Is the FastAPI server running?"}
    except requests.HTTPError as e:
        return {"ok": False, "error": f"Server error {e.response.status_code}: {e.response.text}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}
def health_check() -> bool:
    try:
        r = requests.get(f"{BASE_URL}/health", timeout=3)
        return r.status_code == 200
    except Exception:
        return False
def search_runbook(incident_text: str) -> dict:
    return _post("/api/search", {"incident_text": incident_text})
def get_all_runbooks() -> dict:
    result = _get("/api/runbooks")
    if result["ok"] and isinstance(result["data"], dict):
        result["data"] = result["data"].get("runbooks", [])
    return result
def get_runbook(runbook_id: str) -> dict:
    return _get(f"/api/runbooks/{runbook_id}")
def run_pipeline(save_to_mongo: bool = False) -> dict:
    return _post("/api/pipeline/run", {"save_to_mongo": save_to_mongo})
def ingest_incident(incident: dict) -> dict:
    return _post("/api/ingest", incident)