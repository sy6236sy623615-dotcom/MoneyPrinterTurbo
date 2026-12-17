"""Test the original Taiwan male voice without substituting another locale."""
import asyncio
import tempfile
from pathlib import Path
import numpy as np

VOICE="zh-TW-YunJheNeural"
async def _test():
    import edge_tts
    from moviepy import AudioFileClip
    report={"voice":VOICE,"status":"failed","attempts":[]}
    for text,rate in (("這是台灣中文語音測試。","+0%"),("您好，歡迎使用影片工作室。","-10%"),("建築防護，安全守護。","+10%")):
        with tempfile.TemporaryDirectory(prefix="mpt-tw-male-") as d:
            path=Path(d)/"test.mp3"
            try:
                await asyncio.wait_for(edge_tts.Communicate(text,VOICE,rate=rate).save(str(path)),timeout=25)
                with AudioFileClip(str(path)) as clip:
                    samples=clip.to_soundarray(fps=8000)
                    if clip.duration<=0 or not samples.size or not np.isfinite(samples).all() or np.max(np.abs(samples))<.001:
                        raise ValueError("No audible audio")
                report["attempts"].append({"rate":rate,"status":"passed"})
                report["status"]="passed" if rate=="+0%" else "partial"
                report["verified_rate"]=rate
                if rate=="+0%": break
            except Exception as exc:
                report["attempts"].append({"rate":rate,"status":"failed","error":str(exc)})
    return report
def diagnose_male():
    return asyncio.run(_test())
if __name__=="__main__":
    import json
    print(json.dumps(diagnose_male(),ensure_ascii=False))
