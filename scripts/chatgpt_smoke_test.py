"""Run a real, silent MoneyPrinterTurbo render with synthetic local inputs.

From repository root: uv run --frozen --python 3.11 python scripts/chatgpt_smoke_test.py
No paid providers, no third-party assets, no publishing. Exits nonzero on failure.
"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

def main():
    from imageio_ffmpeg import get_ffmpeg_exe
    from moviepy import VideoFileClip
    from app.utils import utils

    tasks = Path(utils.task_dir())
    before = set(tasks.glob("*/final-*.mp4"))
    with tempfile.TemporaryDirectory(prefix="mpt-local-smoke-") as tmp:
        d = Path(tmp)
        source = d / "test.mp4"
        script = d / "script.txt"
        script.write_text("這是一段本機影片功能測試。", encoding="utf-8")
        subprocess.run([get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y",
                        "-f", "lavfi", "-i", "testsrc2=size=320x480:rate=24",
                        "-t", "5", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        str(source)], check=True)
        subprocess.run([sys.executable, str(ROOT / "scripts/chatgpt_local_video.py"),
                        "--script-file", str(script), "--material", str(source),
                        "--silent", "--check"], cwd=ROOT, check=True)
        subprocess.run([sys.executable, str(ROOT / "scripts/chatgpt_local_video.py"),
                        "--script-file", str(script), "--material", str(source),
                        "--silent"], cwd=ROOT, check=True)
    outputs = sorted(set(tasks.glob("*/final-*.mp4")) - before)
    if len(outputs) != 1:
        raise RuntimeError(f"Expected exactly one new final video, found {len(outputs)}; run without concurrent jobs")
    result = outputs[0]
    if result.stat().st_size == 0:
        raise RuntimeError("Final video is empty")
    with VideoFileClip(str(result)) as clip:
        if not clip.duration or clip.duration <= 0:
            raise RuntimeError("Invalid video duration")
        frame = clip.get_frame(0)
        if frame.size == 0:
            raise RuntimeError("Cannot decode a frame")
        print(json.dumps({"status":"passed", "scope":"silent local MPT render",
                          "file":str(result.resolve()), "duration_seconds":clip.duration,
                          "width":clip.w, "height":clip.h, "bytes":result.stat().st_size},
                         ensure_ascii=False))
    return 0

if __name__ == "__main__":
    sys.exit(main())
