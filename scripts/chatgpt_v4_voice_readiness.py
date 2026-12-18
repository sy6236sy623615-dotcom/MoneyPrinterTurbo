"""Read-only readiness survey for a separate local GPT-SoVITS environment."""
import shutil
import subprocess
import json
import os
import platform
from pathlib import Path

def readiness(base):
    report={"status":"not_installed_or_verified","platform":platform.platform(),"logical_cpu":os.cpu_count(),"free_disk_gib":round(shutil.disk_usage(base).free/1024**3,1),"gpu":[],"ram_gib":None,"notes":"No model download, training, cloud service or paid API was started."}
    if os.name=="nt":
        try:
            p=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command","(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"],capture_output=True,text=True,timeout=15,check=True)
            report["ram_gib"]=round(int(p.stdout.strip())/1024**3,1)
        except Exception: pass
    gpu=shutil.which("nvidia-smi")
    if gpu:
        try:
            p=subprocess.run([gpu,"--query-gpu=name,memory.total,driver_version","--format=csv,noheader"],capture_output=True,text=True,timeout=10,check=True)
            report["gpu"]=[line for line in p.stdout.splitlines() if line.strip()]
        except Exception: pass
    return report
