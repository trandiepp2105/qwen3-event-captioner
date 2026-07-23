# Qwen3-VL Event Captioner

Module version for generating one retrieval-oriented Vietnamese caption per event.

## Input

```text
videos_dir/
  10.mp4
  11.mp4

event_output_dir/
  10/
    events.json
  11/
    events.json

subtitles_dir/
  10.json
  11.json
```

Each `event_output_dir/{video_id}/events.json` file is a list of event items. Only these fields are required:

```json
{
  "event_id": 0,
  "start_time_sec": 0.0,
  "end_time_sec": 9.267
}
```

Each subtitle JSON file is a list of subtitle items:

```json
{
  "frame_start": 36594,
  "frame_end": 36660,
  "start_time_sec": 1463.76,
  "end_time_sec": 1466.4,
  "text": "subtitle text"
}
```

The module now prefers `start_time_sec` and `end_time_sec` directly if they are present.
If they are missing, it falls back to computing time from `frame_start` and `frame_end` using the video FPS.

## Output

```text
output_dir/
  10.json
  11.json
```

Each output JSON file contains a list:

```json
[
  {
    "event_id": 0,
    "start_time_sec": 0.0,
    "end_time_sec": 9.267,
    "caption": "..."
  }
]
```

## Run

```bash
python main.py \
  --videos_dir /path/to/videos \
  --event_output_dir /path/to/event_output \
  --subtitles_dir /path/to/subtitles \
  --model_path /path/to/Qwen3-VL-model \
  --output_dir /path/to/output \
  --start_index 0 \
  --end_index 100
```

`end_index` is exclusive, so `--start_index 0 --end_index 100` processes video folders with indices `0..99` in the sorted `event_output_dir` folder list.

If you want to process only specific videos, use `--video_ids`. When `--video_ids` is provided, `start_index` and `end_index` are ignored.

Example:

```bash
python main.py \
  --videos_dir /path/to/videos \
  --event_output_dir /path/to/event_output \
  --subtitles_dir /path/to/subtitles \
  --model_path /path/to/Qwen3-VL-model \
  --output_dir /path/to/output \
  --video_ids 10 25 1153
```

## Notes

- No bitsandbytes quantization is used.
- The model is loaded from `--model_path` with `local_files_only=True`.
- Event clips are cut with system `ffmpeg`.
- `qwen-vl-utils` and `decord` are required.
- Output is saved as one JSON file per video: `output_dir/{video_id}.json`.
