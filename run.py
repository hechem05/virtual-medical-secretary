"""Start everything:  python run.py            (API :8000, patient app :8501, staff app :8502)
                     python run.py --demo     (first rebuild the fictional demo database)
                     python run.py --frozen   (clinic clock frozen at Mon 11 Jan 2027 08:00, as in the evaluation)
Stop with Ctrl+C."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FROZEN = "2027-01-11T08:00"


def _use_project_python() -> None:
    """`python run.py` from any Python: if the packages are missing here but the project's .venv exists,
    re-run with the .venv Python; otherwise say exactly what to install."""
    try:
        import fastapi, sqlalchemy, streamlit, sklearn  # noqa: F401,E401
        return
    except ImportError as exc:
        missing = exc.name
    venv_py = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if venv_py.exists() and Path(sys.executable).resolve() != venv_py.resolve():
        print(f"(using the project's environment: {venv_py})")
        child = subprocess.Popen([str(venv_py), str(ROOT / "run.py"), *sys.argv[1:]])
        try:
            sys.exit(child.wait())
        except KeyboardInterrupt:  # Ctrl+C reaches the child too; let it stop its servers
            sys.exit(child.wait())
    sys.exit(f"Missing package '{missing}'. Install the requirements first:\n"
             f"  py -3.11 -m venv .venv\n  .venv\\Scripts\\python -m pip install -r requirements.txt\n"
             f"then run:  python run.py --frozen")


def main() -> None:
    _use_project_python()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--demo", action="store_true", help="rebuild the demo database first")
    ap.add_argument("--frozen", action="store_true", help=f"freeze the clinic clock at {FROZEN}")
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONIOENCODING="utf-8")
    if args.frozen:
        env["SECRETARY_FROZEN_NOW"] = FROZEN
    py = sys.executable
    if args.demo or not (ROOT / "instance" / "secretary.db").exists():
        cmd = [py, "-m", "app.db.demo"] + (["--date", FROZEN] if args.frozen else [])
        subprocess.run(cmd, cwd=ROOT, env=env, check=True)
    st = [py, "-m", "streamlit", "run", "--server.headless", "true", "--browser.gatherUsageStats", "false"]
    procs = [
        subprocess.Popen([py, "-m", "uvicorn", "app.api.main:app", "--port", "8000"], cwd=ROOT, env=env),
        subprocess.Popen(st + ["ui/patient_app.py", "--server.port", "8501"], cwd=ROOT, env=env),
        subprocess.Popen(st + ["ui/staff_app.py", "--server.port", "8502"], cwd=ROOT, env=env),
    ]
    print("\n  API          http://127.0.0.1:8000/docs\n  Patient app  http://localhost:8501\n"
          "  Staff app    http://localhost:8502\n  (Ctrl+C to stop)\n")
    if not args.no_browser:
        time.sleep(4)
        webbrowser.open("http://localhost:8501")
        webbrowser.open("http://localhost:8502")
    try:
        while all(p.poll() is None for p in procs):
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for p in procs:
            p.terminate()


if __name__ == "__main__":
    main()
