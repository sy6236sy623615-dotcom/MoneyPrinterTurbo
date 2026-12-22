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


def atomic_json(path, data):
    from tempfile import NamedTemporaryFile

    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
    try:
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def recoverable(folder):
    """Only local drafts, never follow redirected job folders or load media."""
    if not folder.is_dir() or folder.resolve() != folder.absolute():
        return
    found = []
    for job in folder.iterdir():
        try:
            if not job.is_dir() or job.resolve() != job:
                continue
            draft = job / "task.json"
            report = job / "integrated-report.json"
            if draft.resolve() != draft or report.resolve() != report or not 0 < draft.stat().st_size <= 20000:
                continue
            if report.exists():
                if report.stat().st_size > 2000000:
                    continue
                record = json.loads(report.read_text(encoding="utf8"))
                if not isinstance(record, dict) or record.get("status") not in ("running", "failed"):
                    continue
            found.append((draft.stat().st_mtime, job.name, draft.read_text(encoding="utf8")))
        except (OSError, ValueError, RuntimeError):
            continue
    yield from sorted(found, reverse=True)
