import json
from typing import List, Dict, Any


def collect_event_subtitles(
    subtitles: List[Dict[str, Any]],
    event_start_sec: float,
    event_end_sec: float,
    video_fps: float,
) -> List[Dict[str, Any]]:
    """Collect subtitle items whose frame span overlaps the event time span."""
    event_start_frame = event_start_sec * video_fps
    event_end_frame = event_end_sec * video_fps

    selected = []
    for item in subtitles:
        if "frame_start" not in item or "frame_end" not in item:
            continue

        sub_start_frame = float(item["frame_start"])
        sub_end_frame = float(item["frame_end"])

        # Overlap condition.
        if sub_end_frame < event_start_frame or sub_start_frame > event_end_frame:
            continue

        text = str(item.get("text", "")).replace("\n", " ").strip()
        if not text:
            continue

        abs_start_sec = sub_start_frame / video_fps
        abs_end_sec = sub_end_frame / video_fps

        selected.append({
            "start_time_sec": round(abs_start_sec, 3),
            "end_time_sec": round(abs_end_sec, 3),
            "relative_start_sec": round(abs_start_sec - event_start_sec, 3),
            "relative_end_sec": round(abs_end_sec - event_start_sec, 3),
            "text": text,
        })

    return selected


def format_subtitle_block(event_subtitles: List[Dict[str, Any]]) -> str:
    if not event_subtitles:
        return "[]"

    compact = []
    for item in event_subtitles:
        compact.append({
            "relative_time": f'{item["relative_start_sec"]:.3f}s - {item["relative_end_sec"]:.3f}s',
            "text": item["text"],
        })

    return json.dumps(compact, ensure_ascii=False, indent=2)
