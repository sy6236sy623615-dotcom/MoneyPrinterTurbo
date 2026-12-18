"""User-selected, local-only media and completed renders."""
import hashlib
import json
from datetime import datetime
from pathlib import Path


def library_files(folder, extensions, limit):
    if not folder.is_dir() or folder.is_symlink():
        return {}
    return {p.name:p for p in sorted(folder.iterdir())
            if p.suffix.lower() in extensions and p.is_file()
            and not p.is_symlink() and p.resolve().parent==folder.resolve()
            and 0 < p.stat().st_size <= limit}


def save_assets(folder, assets, extensions):
    if folder.is_symlink():
        raise ValueError("素材庫不得使用符號連結")
    folder.mkdir(parents=True,exist_ok=True)
    for name,data in assets:
        suffix=Path(name).suffix.lower()
        if suffix not in extensions or not data or len(data)>45*1024*1024:
            raise ValueError("素材格式或容量不符")
        path=folder/(hashlib.sha256(data).hexdigest()+suffix)
        try:
            with path.open("xb") as stream:
                stream.write(data)
        except FileExistsError:
            if path.is_symlink() or path.stat().st_size!=len(data) or path.read_bytes()!=data:
                raise ValueError("素材庫檔案衝突")


def completed(folder):
    for report in sorted(folder.glob("*/integrated-report.json"),
                         key=lambda p:p.stat().st_mtime,reverse=True):
        try:
            if report.is_symlink() or report.parent.is_symlink() or report.stat().st_size>2000000:
                continue
            record=json.loads(report.read_text(encoding="utf8"))
            movie=report.parent/"final-enterprise.mp4"
            if isinstance(record,dict) and record.get("status")=="passed" and movie.is_file() and not movie.is_symlink():
                yield datetime.fromtimestamp(report.stat().st_mtime),movie
        except (OSError,ValueError):
            continue
