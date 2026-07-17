from dataclasses import dataclass
from pathlib import Path
from typing import Optional, List


@dataclass
class CaptionConfig:
    videos_dir: Path
    event_output_dir: Path
    subtitles_dir: Path
    model_path: Path
    output_dir: Path

    start_index: int = 0
    end_index: Optional[int] = None
    video_ids: Optional[List[str]] = None

    # Video input to Qwen3-VL. This is sampling FPS inside each event clip.
    # Lower values are faster and use less VRAM.
    video_sample_fps: float = 0.5

    # Qwen-VL visual token budget.
    min_pixels: int = 128 * 128
    max_pixels: int = 256 * 256
    image_patch_size: int = 16

    # Generation.
    max_new_tokens: int = 256
    do_sample: bool = False
    temperature: Optional[float] = None
    top_p: Optional[float] = None

    # Model loading. No bitsandbytes/4-bit quantization is used.
    torch_dtype: str = "float16"  # "auto", "float16", "bfloat16", "float32"
    device_map: str = "auto"
    local_files_only: bool = True
    trust_remote_code: bool = True

    # Clip extraction.
    tmp_dir: Optional[Path] = None
    clip_codec: str = "copy"  # "copy" or "h264"; copy is faster, h264 is safer
    ffmpeg_loglevel: str = "error"

    # Processing behavior.
    overwrite: bool = False
    save_every_event: bool = True
    continue_on_error: bool = True
