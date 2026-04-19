import re
from dataclasses import dataclass


@dataclass
class Segment:
    id: int
    start_ms: int
    end_ms: int
    text: str


def _time_to_ms(time_str: str) -> int:
    """Convert SRT timestamp (HH:MM:SS,mmm) to milliseconds."""
    h, m, s_ms = time_str.split(':')
    s, ms = s_ms.replace('.', ',').split(',')
    return int(h) * 3_600_000 + int(m) * 60_000 + int(s) * 1_000 + int(ms)


def parse_srt(content: str) -> list[Segment]:
    """Parse SRT content string into a list of Segment objects."""
    pattern = re.compile(
        r'(\d+)\r?\n'
        r'(\d{2}:\d{2}:\d{2}[,\.]\d{3})\s-->\s(\d{2}:\d{2}:\d{2}[,\.]\d{3})\r?\n'
        r'([\s\S]*?)(?=\r?\n\r?\n|\Z)',
    )

    segments: list[Segment] = []
    for match in pattern.finditer(content.strip()):
        text = match.group(4).strip().replace('\r\n', ' ').replace('\n', ' ')
        if not text:
            continue
        segments.append(Segment(
            id=int(match.group(1)),
            start_ms=_time_to_ms(match.group(2)),
            end_ms=_time_to_ms(match.group(3)),
            text=text,
        ))

    return segments
