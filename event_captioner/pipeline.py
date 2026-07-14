from pathlib import Path
from typing import Dict, Any, List

from tqdm import tqdm

from .config import CaptionConfig
from .io_utils import (
    load_json,
    save_json,
    list_videos,
    get_sidecar_json,
    validate_event_item,
)
from .video_utils import get_video_fps, make_tmp_dir, cut_event_clip
from .subtitles import collect_event_subtitles, format_subtitle_block
from .prompt_builder import CaptionPromptBuilder
from .model import Qwen3EventCaptioner


class EventCaptionPipeline:
    def __init__(self, config: CaptionConfig):
        self.config = config
        self.prompt_builder = CaptionPromptBuilder()
        self.captioner = Qwen3EventCaptioner(config)

    def run(self) -> None:
        videos = list_videos(self.config.videos_dir)
        if len(videos) == 0:
            raise RuntimeError(f"No video files found in: {self.config.videos_dir}")

        start = max(0, int(self.config.start_index))
        end = self.config.end_index
        if end is None:
            selected = videos[start:]
        else:
            selected = videos[start:int(end)]

        print(f"Found {len(videos)} video(s).")
        print(f"Processing {len(selected)} video(s), index range [{start}, {end}).")

        self.config.output_dir.mkdir(parents=True, exist_ok=True)

        for video_idx, video_path in enumerate(selected, start=start):
            try:
                self.process_one_video(video_idx, video_path)
            except Exception as e:
                if self.config.continue_on_error:
                    print(f"[ERROR] Failed video index={video_idx}, path={video_path}: {repr(e)}")
                    continue
                raise

    def process_one_video(self, video_idx: int, video_path: Path) -> None:
        stem = video_path.stem
        event_path = get_sidecar_json(self.config.events_dir, video_path)
        subtitle_path = get_sidecar_json(self.config.subtitles_dir, video_path)
        output_path = self.config.output_dir / f"{stem}.json"

        if output_path.exists() and not self.config.overwrite:
            print(f"[SKIP] index={video_idx} video={video_path.name}, output exists: {output_path}")
            return

        if not event_path.exists():
            raise FileNotFoundError(f"Event file not found for video {video_path.name}: {event_path}")

        events = load_json(event_path)
        if not isinstance(events, list):
            raise ValueError(f"Event file must contain a list: {event_path}")

        subtitles = []
        if subtitle_path.exists():
            subtitles = load_json(subtitle_path)
            if not isinstance(subtitles, list):
                raise ValueError(f"Subtitle file must contain a list: {subtitle_path}")
        else:
            print(f"[WARN] Subtitle file not found for {video_path.name}: {subtitle_path}; using empty subtitles.")

        fps = get_video_fps(video_path)

        print(f"\n[VIDEO] index={video_idx} name={video_path.name} events={len(events)} fps={fps:.4f}")

        results: List[Dict[str, Any]] = []

        with make_tmp_dir(self.config.tmp_dir) as tmp:
            tmp_dir = Path(tmp)

            for event_index, event in enumerate(tqdm(events, desc=f"Captioning {stem}")):
                try:
                    validate_event_item(event, event_path, event_index)

                    event_id = event.get("event_id", event_index)
                    start_sec = float(event["start_time_sec"])
                    end_sec = float(event["end_time_sec"])

                    if end_sec <= start_sec:
                        raise ValueError(f"Invalid event time: start={start_sec}, end={end_sec}")

                    event_subtitles = collect_event_subtitles(
                        subtitles=subtitles,
                        event_start_sec=start_sec,
                        event_end_sec=end_sec,
                        video_fps=fps,
                    )
                    subtitle_block = format_subtitle_block(event_subtitles)
                    prompt = self.prompt_builder.build(subtitle_block)

                    clip_path = tmp_dir / f"{stem}_event_{event_id}.mp4"
                    cut_event_clip(
                        video_path=video_path,
                        start_sec=start_sec,
                        end_sec=end_sec,
                        output_path=clip_path,
                        codec=self.config.clip_codec,
                        loglevel=self.config.ffmpeg_loglevel,
                    )

                    caption, raw_response = self.captioner.caption_clip(clip_path, prompt)

                    item = {
                        "event_id": event_id,
                        "start_time_sec": start_sec,
                        "end_time_sec": end_sec,
                        "caption": caption,
                    }
                    results.append(item)

                    if self.config.save_every_event:
                        save_json(results, output_path)

                except Exception as e:
                    if not self.config.continue_on_error:
                        raise

                    error_item = {
                        "event_id": event.get("event_id", event_index),
                        "start_time_sec": event.get("start_time_sec"),
                        "end_time_sec": event.get("end_time_sec"),
                        "caption": "",
                        "error": repr(e),
                    }
                    results.append(error_item)

                    if self.config.save_every_event:
                        save_json(results, output_path)

                    print(f"[ERROR] video={stem}, event_index={event_index}: {repr(e)}")

        save_json(results, output_path)
        print(f"[DONE] Saved: {output_path}")
