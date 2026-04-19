import json
import logging
import shutil
import traceback
import uuid
from pathlib import Path

import os
from dotenv import load_dotenv
load_dotenv()

_env_path = Path(".env").resolve()
_key = os.environ.get("GOOGLE_API_KEY", "")
print(f"[env] .env path: {_env_path} (exists={_env_path.exists()})")
print(f"[env] GOOGLE_API_KEY | len={len(_key)} | prefixo={_key[:6]!r} | sufixo={_key[-4:]!r}")

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("video-editor")

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from analyzers.algorithmic import analyze_algorithmically, detect_silences
from analyzers.llm_analyzer import analyze_ambiguous
from editor.ffmpeg_cutter import apply_cuts
from parsers.roteiro_parser import parse_roteiro
from parsers.srt_parser import parse_srt
from transcription.whisper_transcriber import transcribe_video

# ── App setup ─────────────────────────────────────────────────────────────────

app = FastAPI(title="Video Editor API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3100"],
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = Path("uploads")
OUTPUT_DIR = Path("outputs")
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _save_upload(upload: UploadFile, dest: Path) -> None:
    with open(dest, "wb") as f:
        shutil.copyfileobj(upload.file, f)


def _save_inputs(video: UploadFile, roteiro: UploadFile, srt: UploadFile | None):
    """Persist uploaded files to a per-job directory. Returns (job_id, job_dir, paths)."""
    job_id = str(uuid.uuid4())
    job_dir = UPLOAD_DIR / job_id
    job_dir.mkdir(parents=True)

    video_path = job_dir / (video.filename or "video.mp4")
    roteiro_path = job_dir / "roteiro.docx"
    srt_path = job_dir / "subtitles.srt" if srt else None

    _save_upload(video, video_path)
    _save_upload(roteiro, roteiro_path)
    if srt and srt_path:
        _save_upload(srt, srt_path)

    return job_id, job_dir, video_path, roteiro_path, srt_path


def _process(video_path: Path, roteiro_path: Path, srt_path: Path | None) -> list[dict]:
    """
    Core pipeline: produce a list of segment decisions.
    If `srt_path` is provided, uses it. Otherwise transcribes the video locally.
    """
    log.info(f"Parsing roteiro: {roteiro_path}")
    dialogues = parse_roteiro(str(roteiro_path))
    log.info(f"Roteiro retornou {len(dialogues)} linhas de diálogo")
    if not dialogues:
        raise HTTPException(
            status_code=400,
            detail=(
                "Coluna 'Diálogo' não encontrada no roteiro. "
                "Verifique se o DOCX tem uma tabela com uma coluna chamada exatamente 'Diálogo'."
            ),
        )

    # Get segments — from SRT if given, otherwise transcribe locally
    if srt_path and srt_path.exists():
        log.info("Usando SRT fornecido")
        segments = parse_srt(srt_path.read_text(encoding="utf-8-sig"))
    else:
        log.info("Transcrevendo vídeo com Whisper (pode demorar alguns minutos na primeira vez)...")
        segments = transcribe_video(str(video_path))
        log.info(f"Whisper retornou {len(segments)} segmentos")

    if not segments:
        raise HTTPException(
            status_code=400,
            detail="Nenhuma fala encontrada no vídeo. Verifique se o arquivo tem áudio audível.",
        )

    # Algorithmic pass — zero tokens
    silences = detect_silences(str(video_path))
    decisions = analyze_algorithmically(segments, dialogues, silences)

    # LLM pass — only for ambiguous segments, single batched call
    ambiguous_payload = [
        {
            "id": d.segment.id,
            "ator_disse": d.segment.text,
            "roteiro_diz": d.best_match,
            "score": d.score,
        }
        for d in decisions if d.action == "ambiguo"
    ]

    llm_map: dict[int, dict] = {}
    if ambiguous_payload:
        llm_map = {r["id"]: r for r in analyze_ambiguous(ambiguous_payload)}

    # Consolidate
    result = []
    for d in decisions:
        action, motivo = d.action, d.motivo
        if d.action == "ambiguo":
            resolved = llm_map.get(d.segment.id)
            if resolved:
                action = resolved["acao"]
                motivo = resolved.get("motivo", "")
            else:
                action = "manter"
        result.append({
            "id": d.segment.id,
            "start_ms": d.segment.start_ms,
            "end_ms": d.segment.end_ms,
            "text": d.segment.text,
            "action": action,
            "motivo": motivo,
            "score": d.score,
        })

    return result


def _stats(segments: list[dict]) -> dict:
    cortar = [s for s in segments if s["action"] == "cortar"]
    total_cut_ms = sum(s["end_ms"] - s["start_ms"] for s in cortar)
    return {
        "total": len(segments),
        "cortar": len(cortar),
        "manter": len(segments) - len(cortar),
        "total_cut_s": round(total_cut_ms / 1000, 1),
    }


def _render_job(job_id: str, segments: list[dict], video_path: str) -> dict:
    keep = sorted(
        [s for s in segments if s["action"] == "manter"],
        key=lambda x: x["start_ms"],
    )
    output_path = str(OUTPUT_DIR / f"{job_id}_editado.mp4")
    apply_cuts(video_path, keep, output_path)

    kept_ms = sum(s["end_ms"] - s["start_ms"] for s in keep)
    total_ms = sum(s["end_ms"] - s["start_ms"] for s in segments)
    return {
        "download_url": f"/download/{job_id}",
        "stats": {
            "duracao_original_s": round(total_ms / 1000, 1),
            "duracao_final_s": round(kept_ms / 1000, 1),
            "removido_s": round((total_ms - kept_ms) / 1000, 1),
        },
    }


# ── Models ────────────────────────────────────────────────────────────────────

class RenderRequest(BaseModel):
    job_id: str
    overrides: list[dict] = []


# ── Routes ────────────────────────────────────────────────────────────────────

@app.post("/analyze")
async def analyze(
    video: UploadFile = File(...),
    roteiro: UploadFile = File(...),
    srt: UploadFile | None = File(None),
):
    """Analyze only. Returns cut list for review. SRT is optional."""
    job_id, job_dir, video_path, roteiro_path, srt_path = _save_inputs(video, roteiro, srt)

    segments = _process(video_path, roteiro_path, srt_path)

    state = {"video_path": str(video_path), "segments": segments}
    (job_dir / "state.json").write_text(
        json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    return {"job_id": job_id, "segments": segments, "stats": _stats(segments)}


@app.post("/auto")
async def auto(
    video: UploadFile = File(...),
    roteiro: UploadFile = File(...),
):
    """Fully automatic: transcribe + analyze + render in one shot. No review step."""
    try:
        job_id, job_dir, video_path, roteiro_path, _ = _save_inputs(video, roteiro, None)
        log.info(f"[/auto] job_id={job_id} video={video.filename} roteiro={roteiro.filename}")
        segments = _process(video_path, roteiro_path, None)
    except HTTPException:
        raise
    except Exception as e:
        log.error(f"[/auto] erro inesperado:\n{traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {e}")

    state = {"video_path": str(video_path), "segments": segments}
    (job_dir / "state.json").write_text(
        json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    render_result = _render_job(job_id, segments, str(video_path))

    return {
        "job_id": job_id,
        "segments": segments,
        "stats": _stats(segments),
        **render_result,
    }


@app.post("/render")
async def render(req: RenderRequest):
    job_dir = UPLOAD_DIR / req.job_id
    state_file = job_dir / "state.json"
    if not state_file.exists():
        raise HTTPException(status_code=404, detail="Job não encontrado.")

    state = json.loads(state_file.read_text(encoding="utf-8"))
    segments: list[dict] = state["segments"]

    override_map = {o["id"]: o["action"] for o in req.overrides}
    for seg in segments:
        if seg["id"] in override_map:
            seg["action"] = override_map[seg["id"]]

    return _render_job(req.job_id, segments, state["video_path"])


@app.get("/download/{job_id}")
async def download(job_id: str):
    output = OUTPUT_DIR / f"{job_id}_editado.mp4"
    if not output.exists():
        raise HTTPException(status_code=404, detail="Vídeo não encontrado. Renderize primeiro.")
    return FileResponse(str(output), media_type="video/mp4", filename="video_editado.mp4")
