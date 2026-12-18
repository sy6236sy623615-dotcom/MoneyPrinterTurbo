"""Discover and test installed Windows Taiwan Mandarin male voices offline.
No downloads, registry changes, or substitution of another locale.
"""
import base64
import json
import os
import subprocess
import tempfile
from pathlib import Path

PS = r"""
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Speech
$s=New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $voices=@($s.GetInstalledVoices() | Where-Object {$_.Enabled -and $_.VoiceInfo.Culture.Name -eq 'zh-TW' -and $_.VoiceInfo.Gender.ToString() -eq 'Male'})
    if ($voices.Count -eq 0) {
        @{status='unavailable'; reason='No installed zh-TW male SAPI voice'; voices=@()} | ConvertTo-Json -Compress
    } else {
        $s.SelectVoice($voices[0].VoiceInfo.Name)
        $s.SetOutputToWaveFile($env:MPT_VOICE_TEST_WAV)
        $s.Speak([IO.File]::ReadAllText($env:MPT_VOICE_TEST_TEXT,[Text.Encoding]::UTF8))
        $s.SetOutputToNull()
        @{status='generated'; voice=$voices[0].VoiceInfo.Name; culture='zh-TW'; gender='Male'} | ConvertTo-Json -Compress
    }
} finally {$s.Dispose()}
"""

def offline_male():
    if os.name!="nt":
        return {"status":"unavailable","reason":"Windows SAPI only"},None
    with tempfile.TemporaryDirectory(prefix="mpt-sapi-") as directory:
        wav=Path(directory)/"voice.wav"
        script=Path(directory)/"text.txt"
        script.write_text("您好，這是台灣中文離線男聲測試。",encoding="utf-8")
        env=os.environ.copy()
        env.update(MPT_VOICE_TEST_WAV=str(wav),MPT_VOICE_TEST_TEXT=str(script))
        command=base64.b64encode(("[Console]::OutputEncoding=[Text.Encoding]::UTF8\n"+PS).encode("utf-16le")).decode("ascii")
        try:
            proc=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-EncodedCommand",command],env=env,capture_output=True,encoding="utf-8",errors="replace",timeout=40,check=True)
            report=json.loads(proc.stdout.strip())
            if report.get("status")!="generated": return report,None
            import numpy as np
            from moviepy import AudioFileClip
            with AudioFileClip(str(wav)) as clip:
                samples=clip.to_soundarray(fps=8000)
                if not samples.size or not np.isfinite(samples).all() or np.max(np.abs(samples))<.001:
                    raise ValueError("No audible samples")
                report.update(status="passed",seconds=clip.duration)
            return report,wav.read_bytes()
        except Exception as exc:
            return {"status":"failed","reason":str(exc)},None
