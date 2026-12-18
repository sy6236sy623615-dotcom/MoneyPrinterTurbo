"""Bounded sequential FFmpeg audio validation; no MoviePy resampling."""
import subprocess
from pathlib import Path
import numpy as np
from imageio_ffmpeg import get_ffmpeg_exe

RATE=16000
CHANNELS=2
MIN_PEAK=0.001

def inspect_audio(path, *, max_seconds=600):
    path=Path(path)
    if not path.is_file() or not path.stat().st_size:
        raise ValueError("音檔不存在或內容為空")
    cmd=[get_ffmpeg_exe(),"-hide_banner","-nostdin","-loglevel","error","-xerror","-err_detect","explode","-i",str(path),"-map","0:a:0","-vn","-sn","-dn","-t",str(max_seconds+1),"-ar",str(RATE),"-ac",str(CHANNELS),"-c:a","pcm_s16le","-f","s16le","pipe:1"]
    try:
        result=subprocess.run(cmd,capture_output=True,timeout=120,check=False)
    except (OSError,subprocess.TimeoutExpired) as exc:
        raise ValueError("FFmpeg 音訊解碼失敗或逾時") from exc
    if result.returncode or not result.stdout or len(result.stdout)%(2*CHANNELS):
        raise ValueError("FFmpeg 無法解碼有效音軌")
    pcm=np.frombuffer(result.stdout,dtype="<i2").reshape(-1,CHANNELS)
    seconds=len(pcm)/RATE
    if not 0<seconds<=max_seconds:
        raise ValueError(f"音訊長度須在 {max_seconds} 秒以內")
    peak=float(np.max(np.abs(pcm.astype(np.int32))))/32768
    if peak<MIN_PEAK:
        raise ValueError("旁白沒有可用音訊（音量過低或全靜音）")
    return {"seconds":seconds,"peak":peak,"sample_rate":RATE,"channels":CHANNELS}
