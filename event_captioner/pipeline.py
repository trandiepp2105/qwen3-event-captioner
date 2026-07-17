from pathlib import Path
from typing import Dict, Any, List
import traceback

from tqdm import tqdm

from .config import CaptionConfig
from .io_utils import (
    load_json,
    save_json,
    list_event_video_ids,
    get_sidecar_json,
    get_event_json_from_output,
    resolve_video_path,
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
        available_video_ids = list_event_video_ids(self.config.event_output_dir)
        if len(available_video_ids) == 0:
            raise RuntimeError(
                f"No event video directories with events.json found in: {self.config.event_output_dir}"
            )

        if self.config.video_ids:
            selected_ids = []
            missing_ids = []
            available_set = set(available_video_ids)
            for video_id in self.config.video_ids:
                video_id = str(video_id)
                if video_id in available_set:
                    selected_ids.append(video_id)
                else:
                    missing_ids.append(video_id)

            if missing_ids:
                print(f"[WARN] Missing event_output folders for video IDs: {missing_ids}")
            if not selected_ids:
                raise RuntimeError("No valid video_ids matched any folder inside event_output_dir.")
        else:
            start = max(0, int(self.config.start_index))
            end = self.config.end_index
            if end is None:
                selected_ids = available_video_ids[start:]
            else:
                selected_ids = available_video_ids[start:int(end)]

        print(f"Found {len(available_video_ids)} event-output video folder(s).")
        if self.config.video_ids:
            print(f"Processing {len(selected_ids)} video(s) from explicit video_ids.")
        else:
            print(
                f"Processing {len(selected_ids)} video(s), "
                f"index range [{self.config.start_index}, {self.config.end_index})."
            )

        self.config.output_dir.mkdir(parents=True, exist_ok=True)

        for video_idx, video_id in enumerate(selected_ids):
            try:
                self.process_one_video(video_idx, video_id)
            except Exception as e:
                if self.config.continue_on_error:
                    print(f"[ERROR] Failed video index={video_idx}, video_id={video_id}: {repr(e)}")
                    continue
                raise

    def process_one_video(self, video_idx: int, video_id: str) -> None:
        event_path = get_event_json_from_output(self.config.event_output_dir, video_id)
        video_path = resolve_video_path(self.config.videos_dir, video_id)
        if video_path is None:
            raise FileNotFoundError(
                f"Video file not found for video_id={video_id} in {self.config.videos_dir}"
            )

        subtitle_path = get_sidecar_json(self.config.subtitles_dir, video_path)
        output_path = self.config.output_dir / f"{video_id}.json"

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

            for event_index, event in enumerate(tqdm(events, desc=f"Captioning {video_id}")):
                stage = "init"
                clip_path = None
                try:
                    stage = "validate_event"
                    validate_event_item(event, event_path, event_index)

                    event_id = event.get("event_id", event_index)
                    start_sec = float(event["start_time_sec"])
                    end_sec = float(event["end_time_sec"])

                    if end_sec <= start_sec:
                        raise ValueError(f"Invalid event time: start={start_sec}, end={end_sec}")

                    stage = "collect_subtitles"
                    event_subtitles = collect_event_subtitles(
                        subtitles=subtitles,
                        event_start_sec=start_sec,
                        event_end_sec=end_sec,
                        video_fps=fps,
                    )
                    stage = "build_prompt"
                    subtitle_block = format_subtitle_block(event_subtitles)
                    prompt = self.prompt_builder.build(subtitle_block)

                    clip_path = tmp_dir / f"{video_id}_event_{event_id}.mp4"
                    stage = "cut_event_clip"
                    cut_event_clip(
                        video_path=video_path,
                        start_sec=start_sec,
                        end_sec=end_sec,
                        output_path=clip_path,
                        codec=self.config.clip_codec,
                        loglevel=self.config.ffmpeg_loglevel,
                    )

                    stage = "caption_clip"
                    caption, raw_response = self.captioner.caption_clip(clip_path, prompt)

                    item = {
                        "event_id": event_id,
                        "start_time_sec": start_sec,
                        "end_time_sec": end_sec,
                        "caption": caption,
                    }
                    results.append(item)

                    if self.config.save_every_event:
                        stage = "save_json_success"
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
                        try:
                            save_json(results, output_path)
                        except Exception as save_error:
                            print(
                                f"[ERROR] video={video_id}, event_index={event_index}, "
                                f"stage=save_json_error_item, output_path={output_path}: {repr(save_error)}"
                            )

                    clip_exists = bool(clip_path is not None and clip_path.exists())
                    clip_size = clip_path.stat().st_size if clip_exists else None
                    print(
                        f"[ERROR] video={video_id}, event_index={event_index}, stage={stage}, "
                        f"video_path={video_path}, output_path={output_path}, "
                        f"clip_path={clip_path}, clip_exists={clip_exists}, clip_size={clip_size}: {repr(e)}"
                    )
                    if isinstance(e, PermissionError):
                        print("[TRACEBACK]")
                        print(traceback.format_exc())

        save_json(results, output_path)
        print(f"[DONE] Saved: {output_path}")
