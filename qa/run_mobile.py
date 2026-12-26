"""Run each local QA journey in isolation and report only test locations on failure."""
import os
from pathlib import Path
import runpy
import subprocess
import sys
import traceback

QA = Path(__file__).resolve().parent
JOURNEYS = (
    "checkout", "compatibility", "partner_portal", "partner_motion", "partner_application", "admin_panel",
    "companions", "studio_assets",
    "music", "quiet_voice", "mobile", "placement", "daily", "cities", "voice",
    "call_latency", "call_stream", "handsfree", "continuous_call", "lesson_states", "styles", "lesson_coach",
    "course_pace", "review", "route_preview", "conversation", "open_practice", "chat_recorder",
    "character_motion", "call_room", "viewport", "continuity", "wardrobe", "rescue", "pet_home", "studio", "load",
)


def main():
    if len(sys.argv) == 1:
        for name in JOURNEYS:
            print(f"Running {name}", flush=True)
            result = subprocess.run([sys.executable, __file__, name])
            if result.returncode:
                raise SystemExit(result.returncode)
        return
    name = sys.argv[1]
    if name not in JOURNEYS:
        raise SystemExit("Unknown QA journey")
    try:
        runpy.run_path(str(QA / (name + ".py")), run_name="__main__")
    except Exception as error:
        if os.environ.get("GITHUB_ACTIONS"):
            frames = [f for f in traceback.extract_tb(error.__traceback__) if Path(f.filename).parent == QA]
            frame = frames[-1]
            print(f"::error file=qa/{Path(frame.filename).name},line={frame.lineno}::"
                  f"{name} failed at {Path(frame.filename).name} {frame.lineno} in {frame.name} ({type(error).__name__})", flush=True)
        raise


if __name__ == "__main__":
    main()
