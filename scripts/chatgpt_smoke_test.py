"""Run a MoneyPrinterTurbo render with synthetic local inputs.

Use the Windows installer or the dependency-only environment Python -X utf8.
No paid providers, no third-party assets, no publishing. Exits nonzero on failure.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--voice", action="store_true", help="Test online Edge TTS and subtitle generation")
    args = parser.parse_args()
    mode = [] if args.voice else ["--silent"]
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
                        "-f", "lavfi", "-i", "testsrc2=size=720x1280:rate=24",
                        "-t", "12", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        str(source)], check=True)
        with VideoFileClip(str(source)) as fixture:
            if min(fixture.w, fixture.h) < 480 or fixture.duration < 5:
                raise RuntimeError("Synthetic test input does not meet MPT material requirements")
            print(f"Test input validated: {fixture.w}x{fixture.h}, {fixture.duration}s", flush=True)
        subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts/chatgpt_local_video.py"),
                        "--script-file", str(script), "--material", str(source),
                        *mode, "--check"], cwd=ROOT, check=True)
        subprocess.run([sys.executable, str(ROOT / "scripts/chatgpt_local_video.py"),
                        "--script-file", str(script), "--material", str(source),
                        *mode], cwd=ROOT, check=True)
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
        if (clip.w, clip.h) != (1080, 1920):
            raise RuntimeError(f"Unexpected portrait resolution: {clip.w}x{clip.h}")
        subtitle = result.parent / "subtitle.srt"
        if args.voice:
            if clip.audio is None or not clip.audio.duration:
                raise RuntimeError("Voice track missing")
            if not subtitle.is_file() or "-->" not in subtitle.read_text(encoding="utf-8-sig"):
                raise RuntimeError("Timed subtitle file missing")
            import numpy as np
            samples = clip.audio.to_soundarray(fps=8000)
            if not np.isfinite(samples).all() or np.max(np.abs(samples)) < 0.001:
                raise RuntimeError("Voice track silent or invalid")
        print(json.dumps({"status":"passed", "scope":"Edge TTS + subtitle + render" if args.voice else "silent local MPT render",
                          "file":str(result.resolve()), "duration_seconds":clip.duration,
                          "width":clip.w, "height":clip.h, "bytes":result.stat().st_size, "subtitle_file":str(subtitle) if args.voice else None, "audio_present":clip.audio is not None},
                         ensure_ascii=False))
    return 0

if __name__ == "__main__":
    sys.exit(main())
