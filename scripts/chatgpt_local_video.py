"""Local, no-paid-API MoneyPrinterTurbo launcher for a terminal-capable agent.

Run from the fork with Python 3.11+ and uv installed:
  python scripts/chatgpt_local_video.py --script-file script.txt --material photo.jpg --material clip.mp4
The script and assets stay on the machine. Edge TTS sends the narration to its
online service; use --silent for no voice. No automatic posting or cloud upload.
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--script-file", required=True, type=Path)
    p.add_argument("--material", action="append", required=True, type=Path)
    p.add_argument("--aspect", choices=["9:16", "16:9", "1:1"], default="9:16")
    p.add_argument("--silent", action="store_true", help="Disable online voice synthesis")
    p.add_argument("--check", action="store_true", help="Validate inputs without running the generator")
    a = p.parse_args()
    if not a.script_file.is_file():
        p.error("Script file not found")
    script = a.script_file.read_text(encoding="utf-8-sig").strip()
    if not script:
        p.error("Script is empty")
    paths = [x.resolve() for x in a.material]
    if any(not x.is_file() or "," in str(x) for x in paths):
        p.error("Each material must be an existing file with no comma in its path")
    uv = shutil.which("uv")
    if not uv:
        p.error("uv not installed or not on PATH")
    if not (ROOT / "cli.py").is_file():
        p.error("MoneyPrinterTurbo cli.py not found")
    if a.check:
        print("Input checks passed; video generation has not been run.")
        return 0
    command = [uv, "run", "--frozen", "--python", "3.11", "python", "cli.py",
               "--video-script", script, "--video-source", "local",
               "--video-materials", ",".join(str(x) for x in paths),
               "--video-aspect", a.aspect, "--video-count", "1",
               "--video-concat-mode", "sequential", "--video-fit-mode", "contain",
               "--voice-name", "no-voice" if a.silent else "zh-TW-HsiaoChenNeural",
               "--bgm-type", "none", "--stop-at", "video",
               "--no-subtitle-enabled" if a.silent else "--subtitle-enabled"]
    env = os.environ.copy()
    env['PYTHONUTF8'] = '1'
    env['PYTHONIOENCODING'] = 'utf-8'
    return subprocess.run(command, cwd=ROOT, env=env, check=False).returncode

if __name__ == "__main__":
    sys.exit(main())
