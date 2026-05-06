"""Streamlit Cloud entry point for MoorWatch.

Streamlit Cloud expects a top-level Python file as the application entry.
This file simply runs the actual dashboard which lives in the dashboard/
package. The dashboard module already handles all the layout, data
discovery, and rendering — this is just an indirection for the host's
auto-detection.

For local development, the canonical command remains:

    streamlit run dashboard/app.py

For Streamlit Cloud deployment, the host runs:

    streamlit run streamlit_app.py
"""
from pathlib import Path

# Streamlit's runtime expects to execute the file's contents.  We satisfy this
# by reading the dashboard module's source and exec-ing it in the current
# namespace, which preserves Streamlit's standard module-level execution model.
DASHBOARD_PATH = Path(__file__).resolve().parent / "dashboard" / "app.py"
exec(compile(DASHBOARD_PATH.read_text(), str(DASHBOARD_PATH), "exec"))
