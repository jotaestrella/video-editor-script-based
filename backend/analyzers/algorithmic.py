import re
import subprocess
from dataclasses import dataclass, field

from rapidfuzz import fuzz, process as fuzz_process

from parsers.srt_parser import Segment

# ── Tuning constants ──────────────────────────────────────────────────────────
SILENCE_DB = -30          # dB threshold for silence detection
SILENCE_MIN_S = 0.5       # minimum silence duration to consider (seconds)
FILLER_RATIO = 0.6        # segment is "filler" if ≥60 % of words are fillers
REPETITION_WINDOW = 3     # look back at last N segments for repetition check
REPETITION_SCORE = 85     # fuzz.ratio score above which = repetition
KEEP_THRESHOLD = 85       # fuzzy score → keep without LLM
CUT_THRESHOLD = 20        # fuzzy score → cut without LLM
# Between CUT_THRESHOLD and KEEP_THRESHOLD → send to LLM

FILLER_RE = re.compile(
    r'^(é+|ã+|hm+|hmm+|ah+|uh+|eh+|então|né|tipo|sabe|cara|tá|tô|opa|certo|ok|okay)$',
    re.IGNORECASE,
)


@dataclass
class Decision:
    segment: Segment
    action: str          # "manter" | "cortar" | "ambiguo"
    motivo: str = ""
    score: int = 0
    best_match: str = ""


# ── Silence detection ─────────────────────────────────────────────────────────

def detect_silences(video_path: str) -> list[dict]:
    """Run FFmpeg silencedetect and return list of {start_ms, end_ms} dicts."""
    cmd = [
        'ffmpeg', '-i', video_path,
        '-af', f'silencedetect=noise={SILENCE_DB}dB:d={SILENCE_MIN_S}',
        '-f', 'null', '-',
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)

    silences: list[dict] = []
    start_ms: float | None = None

    for line in result.stderr.splitlines():
        if 'silence_start' in line:
            m = re.search(r'silence_start: ([\d.]+)', line)
            if m:
                start_ms = float(m.group(1)) * 1000
        if 'silence_end' in line and start_ms is not None:
            m = re.search(r'silence_end: ([\d.]+)', line)
            if m:
                silences.append({
                    'start_ms': int(start_ms),
                    'end_ms': int(float(m.group(1)) * 1000),
                })
                start_ms = None

    return silences


def _in_silence(segment: Segment, silences: list[dict]) -> bool:
    mid = (segment.start_ms + segment.end_ms) / 2
    return any(s['start_ms'] <= mid <= s['end_ms'] for s in silences)


# ── Filler-word detection ─────────────────────────────────────────────────────

def _is_filler(text: str) -> bool:
    words = text.split()
    if not words:
        return False
    filler_count = sum(1 for w in words if FILLER_RE.match(w))
    return filler_count / len(words) >= FILLER_RATIO


# ── Repetition detection ──────────────────────────────────────────────────────

def _is_repetition(segment: Segment, recent: list[Segment]) -> bool:
    for prev in recent:
        if fuzz.ratio(segment.text.lower(), prev.text.lower()) >= REPETITION_SCORE:
            return True
    return False


# ── Fuzzy match against roteiro ───────────────────────────────────────────────

def _fuzzy_match(text: str, dialogues: list[str]) -> tuple[int, str]:
    if not dialogues:
        return 0, ""
    result = fuzz_process.extractOne(text, dialogues, scorer=fuzz.partial_ratio)
    return (int(result[1]), result[0]) if result else (0, "")


# ── Main entry point ──────────────────────────────────────────────────────────

def analyze_algorithmically(
    segments: list[Segment],
    dialogues: list[str],
    silences: list[dict],
) -> list[Decision]:
    """
    Classify every SRT segment without using the LLM.
    Ambiguous segments (score between thresholds) are returned with action='ambiguo'
    and must be resolved by the LLM analyzer.
    """
    decisions: list[Decision] = []

    for i, seg in enumerate(segments):
        recent = segments[max(0, i - REPETITION_WINDOW):i]

        # 1. Silence
        if _in_silence(seg, silences):
            decisions.append(Decision(seg, "cortar", "silêncio detectado"))
            continue

        # 2. Filler words
        if _is_filler(seg.text):
            decisions.append(Decision(seg, "cortar", "vício de linguagem"))
            continue

        # 3. Repetition
        if _is_repetition(seg, recent):
            decisions.append(Decision(seg, "cortar", "repetição"))
            continue

        # 4. Fuzzy match against roteiro
        score, best_match = _fuzzy_match(seg.text, dialogues)

        if score >= KEEP_THRESHOLD:
            decisions.append(Decision(seg, "manter", "", score, best_match))
        elif score <= CUT_THRESHOLD:
            decisions.append(Decision(seg, "cortar", "não corresponde ao roteiro", score, best_match))
        else:
            decisions.append(Decision(seg, "ambiguo", "", score, best_match))

    return decisions
