"""Explicitly approved, local-only video jobs; no remote execution endpoint."""
import json
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
BASE = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "MPT-ChatGPT"
PRODUCTION = BASE / "production" / "jobs"
EXTS = {".jpg", ".jpeg", ".png", ".webp", ".mp4", ".mov", ".avi", ".mkv"}
MAX_BYTES = 150 * 1024 * 1024

def parse_request(raw):
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > 20000:
        raise ValueError("任務文字太長")
    data = json.loads(raw)
    if not isinstance(data, dict) or set(data) - {"script", "aspect", "voice"}:
        raise ValueError("任務只允許 script、aspect、voice 欄位")
    script = data.get("script")
    aspect = data.get("aspect", "9:16")
    voice = data.get("voice", False)
    if not isinstance(script, str) or not script.strip() or len(script) > 2000 or "\x00" in script:
        raise ValueError("請提供 1–2000 字有效腳本")
    if aspect not in ("9:16", "16:9", "1:1") or type(voice) is not bool:
        raise ValueError("比例或配音設定不正確")
    return {"script": script.strip(), "aspect": aspect, "voice": voice}

def run_job(request, assets, *, output_root=None):
    request = parse_request(json.dumps(request, ensure_ascii=False))
    if not 1 <= len(assets) <= 12:
        raise ValueError("請選擇 1–12 個本機素材")
    if sum(len(data) for _, data in assets) > MAX_BYTES:
        raise ValueError("素材總大小不得超過 150 MiB")
    for name, data in assets:
        if Path(name).suffix.lower() not in EXTS or not data:
            raise ValueError("素材格式不支援或檔案為空")
    job = (Path(output_root) if output_root else PRODUCTION) / uuid4().hex
    job.mkdir(parents=True, exist_ok=False)
    incoming = job / "input"
    incoming.mkdir()
    script_file = incoming / "script.txt"
    script_file.write_text(request["script"], encoding="utf-8")
    cmd = [sys.executable, "-X", "utf8", str(ROOT / "scripts/chatgpt_local_video.py"),
           "--script-file", str(script_file), "--aspect", request["aspect"]]
    for index, (name, data) in enumerate(assets):
        # Never use supplied names as paths or shell arguments.
        material = incoming / (str(index) + Path(name).suffix.lower())
        material.write_bytes(data)
        cmd += ["--material", str(material)]
    if not request["voice"]:
        cmd.append("--silent")
    env = os.environ.copy()
    env.update(MPT_HOME=str(job), PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    log = job / "render.log"
    with log.open("wb") as out:
        result = subprocess.run(cmd, cwd=ROOT, env=env, stdout=out, stderr=subprocess.STDOUT, check=False)
    if result.returncode:
        raise RuntimeError(f"影片生成失敗，請查看本機紀錄：{log}")
    outputs = list((job / "storage" / "tasks").glob("*/final-*.mp4"))
    if len(outputs) != 1 or outputs[0].stat().st_size <= 0:
        raise RuntimeError(f"成品未通過檔案檢查：{log}")
    return outputs[0]
