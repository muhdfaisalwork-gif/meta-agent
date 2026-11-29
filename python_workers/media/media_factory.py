"""
Hardened 3-mode FFmpeg Media & Music Factory + WhisperX 16kHz extraction.
Handles both horizontal 16:9 and already-vertical 9:16 source clips safely.
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import Optional


class MediaFactory:
    """
    Upgraded 03_media_music_mixer.py pipeline + WhisperX 16kHz extraction & safe 9:16 vertical crop.
    """

    @staticmethod
    def extract_whisperx_16khz_wav(input_video: Path, output_wav: Path) -> Path:
        in_path = Path(input_video)
        out_path = Path(output_wav)
        if not in_path.exists():
            raise FileNotFoundError(f"Input video not found: {in_path}")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(in_path),
            "-vn",
            "-acodec",
            "pcm_s16le",
            "-ar",
            "16000",
            "-ac",
            "1",
            str(out_path),
        ]
        subprocess.run(cmd, check=True, capture_output=True)
        return out_path

    @staticmethod
    def mix_three_mode_reel(
        mode: str,
        output_mp4: Path,
        video_path: Optional[Path] = None,
        music_mp3_path: Optional[Path] = None,
        quote_image_path: Optional[Path] = None,
        speaker_center_x_ratio: float = 0.5,
    ) -> Path:
        """
        Mode 1 ('blend_20_85'): Keep 20% original video audio mixed with 85% local MP3 bed + safe 9:16 crop.
        Mode 2 ('replace_music'): Mute original audio, lay 100% MP3 bed + safe 9:16 crop.
        Mode 3 ('quote_card_15s'): Loop a 1080x1920 quote card into a 15-second Reel with MP3 bed.
        """
        if not math.isfinite(speaker_center_x_ratio):
            raise ValueError("speaker_center_x_ratio must be finite")
        clamped_ratio = max(0.0, min(1.0, float(speaker_center_x_ratio)))
        out_path = Path(output_mp4)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        # Guard crop width with min(iw, ih*9/16) so already-vertical 9:16 clips never fail
        crop_filter = (
            f"crop=min(iw\\,ih*9/16):ih:(iw-min(iw\\,ih*9/16))*{clamped_ratio:.3f}:0,"
            "scale=1080:1920,setsar=1"
        )

        if mode == "blend_20_85":
            if video_path is None or music_mp3_path is None:
                raise ValueError("blend_20_85 requires both video_path and music_mp3_path")
            vpath, mpath = Path(video_path), Path(music_mp3_path)
            if not vpath.exists() or not mpath.exists():
                raise FileNotFoundError("video_path or music_mp3_path does not exist")
            cmd = [
                "ffmpeg",
                "-y",
                "-i",
                str(vpath),
                "-stream_loop",
                "-1",
                "-i",
                str(mpath),
                "-filter_complex",
                f"[0:v]{crop_filter}[v];"
                "[0:a]volume=0.20[a0];[1:a]volume=0.85[a1];"
                "[a0][a1]amix=inputs=2:duration=first:dropout_transition=2[a]",
                "-map",
                "[v]",
                "-map",
                "[a]",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "20",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-shortest",
                str(out_path),
            ]
        elif mode == "replace_music":
            if video_path is None or music_mp3_path is None:
                raise ValueError("replace_music requires both video_path and music_mp3_path")
            vpath, mpath = Path(video_path), Path(music_mp3_path)
            if not vpath.exists() or not mpath.exists():
                raise FileNotFoundError("video_path or music_mp3_path does not exist")
            cmd = [
                "ffmpeg",
                "-y",
                "-i",
                str(vpath),
                "-stream_loop",
                "-1",
                "-i",
                str(mpath),
                "-vf",
                crop_filter,
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "20",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-shortest",
                str(out_path),
            ]
        elif mode == "quote_card_15s":
            if quote_image_path is None or music_mp3_path is None:
                raise ValueError("quote_card_15s requires both quote_image_path and music_mp3_path")
            qpath, mpath = Path(quote_image_path), Path(music_mp3_path)
            if not qpath.exists() or not mpath.exists():
                raise FileNotFoundError("quote_image_path or music_mp3_path does not exist")
            cmd = [
                "ffmpeg",
                "-y",
                "-loop",
                "1",
                "-t",
                "15",
                "-i",
                str(qpath),
                "-i",
                str(mpath),
                "-vf",
                "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2",
                "-c:v",
                "libx264",
                "-t",
                "15",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-shortest",
                str(out_path),
            ]
        else:
            raise ValueError(f"Unsupported mixer mode: {mode}")

        subprocess.run(cmd, check=True, capture_output=True)
        return out_path
