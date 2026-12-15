"""API del asistente de bases de la beca Corfo IA 2026.

Endpoints:
  GET  /                 interfaz web
  GET  /health           estado del servicio
  POST /api/preguntar    pregunta en lenguaje natural -> respuesta con citas
  POST /api/requisitos   verificador determinista de requisitos
  GET  /api/consultas    últimas consultas (requiere header X-API-Key)
  GET  /docs             documentación OpenAPI generada por FastAPI
"""
from __future__ import annotations

import secrets
import time
from collections import defaultdict, deque

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse

from . import herramientas
from .agente import responder
from .buscador import cargar_secciones
from .config import RAIZ, Config, cargar_config
from .llm import ClienteGemini
from .registro import Registro
from .schemas import EntradaRequisitos, Pregunta, Respuesta

cfg: Config = cargar_config()
registro = Registro(cfg.db_path)
cliente = ClienteGemini(cfg.gemini_api_key, cfg.gemini_model, cfg.llm_timeout_s) if cfg.llm_activo else None
N_SECCIONES = len(cargar_secciones(cfg.corpus_path))

app = FastAPI(
    title="Asistente de bases — Beca Corfo IA 2026 (no oficial)",
    description="Responde preguntas sobre el procedimiento de postulación citando la sección exacta.",
    version="1.0.0",
)

# --------------------------------------------------------------------------- límite de uso por IP
_ventanas: dict[str, deque] = defaultdict(deque)


def limitar(request: Request) -> None:
    ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "?")).split(",")[0].strip()
    ahora = time.monotonic()
    v = _ventanas[ip]
    while v and ahora - v[0] > 60:
        v.popleft()
    if len(v) >= cfg.consultas_por_minuto:
        raise HTTPException(429, f"Máximo {cfg.consultas_por_minuto} consultas por minuto. Espera un momento.")
    v.append(ahora)


def exigir_api_key(x_api_key: str | None = Header(default=None)) -> None:
    if not cfg.app_api_key:
        raise HTTPException(503, "APP_API_KEY no está configurada en el servidor.")
    if not x_api_key or not secrets.compare_digest(x_api_key, cfg.app_api_key):
        raise HTTPException(401, "API key inválida o ausente (header X-API-Key).")


# --------------------------------------------------------------------------- rutas
@app.get("/", include_in_schema=False)
def inicio() -> FileResponse:
    return FileResponse(RAIZ / "app" / "static" / "index.html")


@app.get("/health")
def health() -> dict:
    return {"estado": "ok", "secciones": N_SECCIONES, "llm_configurado": cfg.llm_activo, "modelo": cfg.gemini_model if cfg.llm_activo else None}


@app.post("/api/preguntar", response_model=Respuesta, dependencies=[Depends(limitar)])
def preguntar(entrada: Pregunta) -> Respuesta:
    if len(entrada.pregunta) > cfg.max_largo_pregunta:
        raise HTTPException(422, f"La pregunta supera {cfg.max_largo_pregunta} caracteres.")
    r = responder(entrada.pregunta, cfg, cliente)
    registro.guardar(entrada.pregunta, r)
    return r


@app.post("/api/requisitos", dependencies=[Depends(limitar)])
def requisitos(entrada: EntradaRequisitos) -> dict:
    return herramientas.verificar_requisitos(**entrada.model_dump())


@app.get("/api/consultas", dependencies=[Depends(exigir_api_key)])
def consultas(limite: int = 20) -> dict:
    limite = max(1, min(limite, 100))
    return {"resumen": registro.resumen(), "ultimas": registro.ultimas(limite)}
