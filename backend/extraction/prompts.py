SYSTEM_PROMPT = """
You are an SRE runbook generator.
Given a set of incident reports, extract ONLY the resolution steps taken.
Output strict JSON. No explanation. No markdown. No extra text.
"""


def build_user_prompt(incidents: list[dict]) -> str:

    formatted = ""
    for i, inc in enumerate(incidents):
        formatted += f"""
Incident {i + 1}:
Title: {inc['title']}
Severity: {inc['severity']}
Resolution: {inc['resolution_notes']}
---"""

    return f"""
Here are {len(incidents)} similar incidents from the same cluster.

{formatted}

Extract the consensus resolution steps across all these incidents.
Steps that appear in more incidents should come first.

Return ONLY this JSON:
{{
  "steps": [
    {{
      "order": 1,
      "action": "exact step that was taken",
      "appeared_in": 7
    }}
  ],
  "total_incidents": {len(incidents)}
}}
"""





