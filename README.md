# Qwen3-VL Event Captioner

Module version for generating one retrieval-oriented Vietnamese caption per event.

## Input

```text
videos_dir/
  10.mp4
  11.mp4

events_dir/
  10.json
  11.json

subtitles_dir/
  10.json
  11.json
```

Each event JSON file is a list of event items. Only these fields are required:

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
  "text": "subtitle text"
}
```

Subtitle time is computed using the FPS of the corresponding video.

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
  --events_dir /path/to/events \
  --subtitles_dir /path/to/subtitles \
  --model_path /path/to/Qwen3-VL-model \
  --output_dir /path/to/output \
  --start_index 0 \
  --end_index 100
```

`end_index` is exclusive, so `--start_index 0 --end_index 100` processes videos with indices `0..99` in the sorted video list.

## Notes

- No bitsandbytes quantization is used.
- The model is loaded from `--model_path` with `local_files_only=True`.
- Event clips are cut with system `ffmpeg`.
- `qwen-vl-utils` and `decord` are required.
