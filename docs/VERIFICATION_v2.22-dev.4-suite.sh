#!/bin/bash
cd "$(dirname "$0")/.."
PYTHONPATH="${PYTHONPATH:+$PYTHONPATH:}backend" python -m pytest -q backend/tests/test_workflow_store.py backend/tests/test_unified_evidence.py backend/tests/test_unified_workflow.py backend/tests/test_unified_designer.py backend/tests/test_tripo_mcp.py backend/tests/test_organic_tripo.py
