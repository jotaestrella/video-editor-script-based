"""
Local audio transcription using faster-whisper.
Runs entirely on CPU — no API calls, zero token consumption.
"""
import os
from faster_whisper import WhisperModel

from parsers.srt_parser import Segment

MODEL_SIZE = os.getenv("WHISPER_MODEL", "small")
LANGUAGE = os.getenv("WHISPER_LANGUAGE", "pt")

_model: WhisperModel | None = None


def _get_model() -> WhisperModel:
    """Lazy-load the Whisper model (downloaded on first use, cached afterwards)."""
    global _model
    if _model is None:
        _model = WhisperModel(
            MODEL_SIZE,
            device="cpu",
            compute_type="int8",  # fast + small memory footprint
        )
    return _model


def transcribe_video(video_path: str) -> list[Segment]:
    """
    Transcribe a video file and return a list of Segment objects
    with the same shape as parse_srt would produce.
    """
    model = _get_model()

    segments_iter, _info = model.transcribe(
        video_path,
        language=LANGUAGE,
        vad_filter=True,           # skip non-speech regions
        beam_size=5,
        condition_on_previous_text=False,
    )

    result: list[Segment] = []
    for i, seg in enumerate(segments_iter, start=1):
        text = seg.text.strip()
        if not text:
            continue
        result.append(Segment(
            id=i,
            start_ms=int(seg.start * 1000),
            end_ms=int(seg.end * 1000),
            text=text,
        ))

    return result
