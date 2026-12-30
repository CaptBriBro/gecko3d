"""Regenerate the frontend contract after approved backend schema changes.
Run from repository root: PYTHONPATH=backend python scripts/generate-workflow-action-schema.py
"""
from pathlib import Path
import json
from forma.services.unified_workflow import WorkflowPlan
root=Path(__file__).resolve().parents[1]
(root/'frontend/src/lib/workflow/action-schema.json').write_text(json.dumps(WorkflowPlan.model_json_schema(),indent=2,ensure_ascii=False,sort_keys=True)+'\n')
