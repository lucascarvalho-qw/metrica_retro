"""Entrada de prévia visual; os dados e cálculos vêm da dashboard principal."""
import os
from pathlib import Path
import runpy

os.environ["DASHBOARD_VISUAL_PREVIEW"] = "1"

runpy.run_path(str(Path(__file__).with_name("dashboard_final.py")), run_name="__main__")
