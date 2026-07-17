import json
from pathlib import Path
from typing import Any, List, Dict, Optional


VIDEO_EXTS = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".m4v"}


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(obj: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    tmp.replace(path)


def list_videos(videos_dir: Path) -> List[Path]:
    if not videos_dir.exists():
        raise FileNotFoundError(f"videos_dir does not exist: {videos_dir}")

    videos = [
        p for p in videos_dir.iterdir()
        if p.is_file() and p.suffix.lower() in VIDEO_EXTS
    ]
    videos = sorted(videos, key=lambda p: p.name)
    return videos


def list_event_video_ids(event_output_dir: Path) -> List[str]:
    if not event_output_dir.exists():
        raise FileNotFoundError(f"event_output_dir does not exist: {event_output_dir}")

    video_ids = [
        p.name for p in event_output_dir.iterdir()
        if p.is_dir() and (p / "events.json").exists()
    ]
    return sorted(video_ids)


def resolve_video_path(videos_dir: Path, video_id: str) -> Optional[Path]:
    for ext in sorted(VIDEO_EXTS):
        path = videos_dir / f"{video_id}{ext}"
        if path.exists() and path.is_file():
            return path
    return None


def get_event_json_from_output(event_output_dir: Path, video_id: str) -> Path:
    return event_output_dir / video_id / "events.json"


def get_sidecar_json(json_dir: Path, video_path: Path) -> Path:
    return json_dir / f"{video_path.stem}.json"


def validate_event_item(event: Dict[str, Any], event_path: Path, index: int) -> None:
    if "start_time_sec" not in event or "end_time_sec" not in event:
        raise ValueError(
            f"Event item #{index} in {event_path} must contain start_time_sec and end_time_sec"
        )
