import os
import subprocess
import tempfile


def _ms_to_s(ms: int) -> float:
    return ms / 1000.0


def apply_cuts(video_path: str, keep_segments: list[dict], output_path: str) -> str:
    """
    Cut `video_path` keeping only the time ranges in `keep_segments`.
    Each segment must have {start_ms, end_ms}.
    Writes result to `output_path` and returns it.
    """
    if not keep_segments:
        raise ValueError("Nenhum segmento para manter após os cortes.")

    with tempfile.TemporaryDirectory() as tmp:
        seg_files: list[str] = []

        for i, seg in enumerate(keep_segments):
            seg_path = os.path.join(tmp, f"seg_{i:04d}.mp4")
            cmd = [
                "ffmpeg", "-y",
                "-ss", str(_ms_to_s(seg["start_ms"])),
                "-to", str(_ms_to_s(seg["end_ms"])),
                "-i", video_path,
                "-c", "copy",
                "-avoid_negative_ts", "make_zero",
                seg_path,
            ]
            subprocess.run(cmd, check=True, capture_output=True)
            seg_files.append(seg_path)

        # Build concat list — use forward slashes for FFmpeg on Windows
        concat_path = os.path.join(tmp, "concat.txt")
        with open(concat_path, "w", encoding="utf-8") as f:
            for sf in seg_files:
                f.write(f"file '{sf.replace(os.sep, '/')}'\n")

        cmd = [
            "ffmpeg", "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", concat_path,
            "-c", "copy",
            output_path,
        ]
        subprocess.run(cmd, check=True, capture_output=True)

    return output_path
