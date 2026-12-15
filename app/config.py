"""Configuración leída desde variables de entorno (nunca desde el código)."""
import os
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _cargar_env(ruta: Path = RAIZ / ".env") -> None:
    """Carga variables desde .env si existe, sin pisar las que ya están definidas.

    En Render no hay .env: las variables se definen en el panel del servicio.
    """
    if not ruta.is_file():
        return
    for linea in ruta.read_text(encoding="utf-8-sig").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        valor = valor.strip().strip('"').strip("'")
        os.environ.setdefault(clave.strip(), valor)


_cargar_env()


def _entero(nombre: str, defecto: int) -> int:
    try:
        return int(os.getenv(nombre, defecto))
    except ValueError:
        return defecto


@dataclass(frozen=True)
class Config:
    gemini_api_key: str | None
    gemini_model: str
    llm_timeout_s: float
    app_api_key: str | None
    db_path: str
    corpus_path: str
    max_largo_pregunta: int
    consultas_por_minuto: int

    @property
    def llm_activo(self) -> bool:
        return bool(self.gemini_api_key)


def cargar_config() -> Config:
    return Config(
        gemini_api_key=os.getenv("GEMINI_API_KEY") or None,
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        llm_timeout_s=float(os.getenv("LLM_TIMEOUT_S", "20")),
        app_api_key=os.getenv("APP_API_KEY") or None,
        db_path=os.getenv("DB_PATH", str(RAIZ / "consultas.db")),
        corpus_path=os.getenv("CORPUS_PATH", str(RAIZ / "data" / "secciones.json")),
        max_largo_pregunta=_entero("MAX_LARGO_PREGUNTA", 500),
        consultas_por_minuto=_entero("CONSULTAS_POR_MINUTO", 10),
    )
