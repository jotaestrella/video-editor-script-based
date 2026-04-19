"""
Gemini-based analyzer for ambiguous segments.

Batch ALL ambiguous segments into a SINGLE Gemini call.
Retries on 503 (overload) with exponential backoff; falls back to a
secondary model if the primary keeps failing.
"""
import json
import logging
import os
import time

from google import genai
from google.genai import types
from google.genai import errors as genai_errors

log = logging.getLogger("video-editor")

PRIMARY_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-2.0-flash")
MAX_RETRIES = 3
BACKOFF_BASE_S = 2.0

SYSTEM = (
    "Você é um editor de vídeo profissional. Decida se cada segmento deve ser cortado. "
    "Corte quando: erro claro do ator, palavra errada que muda o sentido, "
    "improviso que desvia do roteiro. Mantenha quando: variação natural de fala, "
    "conectivo diferente, mesma ideia com palavras distintas. "
    "Responda APENAS com JSON no formato solicitado."
)


def _call_gemini(client: genai.Client, model: str, user_msg: str) -> str:
    response = client.models.generate_content(
        model=model,
        contents=user_msg,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM,
            response_mime_type="application/json",
            temperature=0.0,
            max_output_tokens=16384,
        ),
    )
    return (response.text or "").strip()


def _call_with_retry(client: genai.Client, user_msg: str) -> str:
    """Try primary model with retries, then fallback model."""
    for model in (PRIMARY_MODEL, FALLBACK_MODEL):
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                log.info(f"[gemini] tentativa {attempt}/{MAX_RETRIES} modelo={model}")
                return _call_gemini(client, model, user_msg)
            except genai_errors.ServerError as e:
                # 5xx — backend overloaded; retry with backoff
                wait = BACKOFF_BASE_S * (2 ** (attempt - 1))
                log.warning(f"[gemini] {model} retornou {e}. Aguardando {wait}s...")
                if attempt < MAX_RETRIES:
                    time.sleep(wait)
            except genai_errors.ClientError:
                # 4xx — not going to get better with retries
                raise
        log.warning(f"[gemini] modelo {model} esgotou tentativas, tentando fallback...")
    raise RuntimeError(
        "Gemini indisponível após tentativas nos dois modelos. Tente novamente em alguns minutos."
    )


def analyze_ambiguous(segments: list[dict]) -> list[dict]:
    """
    Send ambiguous segments to Gemini in ONE call.
    Each item must have: id, ator_disse, roteiro_diz, score.
    Returns [{id, acao: "cortar"|"manter", motivo: str}].
    """
    if not segments:
        return []

    user_msg = (
        "Para cada segmento abaixo, o ator disse algo diferente do roteiro. "
        "Decida se deve ser cortado.\n\n"
        f"Segmentos:\n{json.dumps(segments, ensure_ascii=False)}\n\n"
        'Formato de resposta (array JSON):\n'
        '[{"id": N, "acao": "cortar" ou "manter", "motivo": "razão curta"}]'
    )

    client = genai.Client(api_key=os.environ["GOOGLE_API_KEY"])
    log.info(f"[gemini] enviando {len(segments)} segmentos ambíguos")
    raw = _call_with_retry(client, user_msg)

    if not raw:
        log.warning("[gemini] resposta vazia")
        return []

    log.info(f"[gemini] resposta recebida: {len(raw)} chars")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        log.error(f"[gemini] JSON inválido em pos {e.pos}. Últimos 300 chars:\n{raw[-300:]}")
        # Tenta recuperar removendo lixo após o último ']'
        last_bracket = raw.rfind("]")
        if last_bracket > 0:
            try:
                return json.loads(raw[: last_bracket + 1])
            except json.JSONDecodeError:
                pass
        raise
