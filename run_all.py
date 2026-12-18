# runs the whole case study: python run_all.py
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for s in ["01_prepare.py", "02_indices_and_classes.py", "04_checks.py", "03_figures_and_map.py"]:
    print(f"\n=== {s} ===", flush=True)
    if subprocess.run([sys.executable, os.path.join(HERE, "scripts", s)], cwd=os.path.join(HERE, "scripts")).returncode:
        sys.exit(f"{s} failed")
print("\nAll steps finished. Results are in outputs/ (numbers in outputs/summary.json and outputs/checks.json).")
