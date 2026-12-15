"""Registro de consultas en SQLite + log JSON por stdout.

En el plan gratis de Render el disco es efímero: la base se borra al redesplegar
o cuando el servicio se duerme. Sirve para la demo; para persistir, cambiar
`db_path` por un Postgres gestionado.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone

from .schemas import Respuesta

_lock = threading.Lock()

ESQUEMA = """
CREATE TABLE IF NOT EXISTS consultas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL,
    pregunta TEXT NOT NULL,
    tipo TEXT NOT NULL,
    modo TEXT NOT NULL,
    confianza TEXT NOT NULL,
    herramienta TEXT,
    citas TEXT NOT NULL,
    latencia_ms INTEGER NOT NULL
)
"""


class Registro:
    def __init__(self, ruta: str):
        self.ruta = ruta
        with self._conectar() as con:
            con.execute(ESQUEMA)

    def _conectar(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.ruta, timeout=5)
        con.row_factory = sqlite3.Row
        return con

    def guardar(self, pregunta: str, r: Respuesta) -> None:
        fila = {
            "fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "pregunta": pregunta,
            "tipo": r.tipo,
            "modo": r.modo,
            "confianza": r.confianza,
            "herramienta": r.herramienta.nombre if r.herramienta else None,
            "citas": ",".join(r.citas),
            "latencia_ms": r.latencia_ms,
        }
        print(json.dumps({"evento": "consulta", **fila}, ensure_ascii=False), flush=True)
        with _lock, self._conectar() as con:
            # Consulta parametrizada: nunca se arma SQL con texto del usuario.
            con.execute(
                "INSERT INTO consultas (fecha, pregunta, tipo, modo, confianza, herramienta, citas, latencia_ms) "
                "VALUES (:fecha, :pregunta, :tipo, :modo, :confianza, :herramienta, :citas, :latencia_ms)",
                fila,
            )

    def ultimas(self, limite: int = 20) -> list[dict]:
        with self._conectar() as con:
            filas = con.execute("SELECT * FROM consultas ORDER BY id DESC LIMIT ?", (limite,)).fetchall()
        return [dict(f) for f in filas]

    def resumen(self) -> dict:
        with self._conectar() as con:
            total = con.execute("SELECT COUNT(*) FROM consultas").fetchone()[0]
            por_tipo = dict(con.execute("SELECT tipo, COUNT(*) FROM consultas GROUP BY tipo").fetchall())
            por_modo = dict(con.execute("SELECT modo, COUNT(*) FROM consultas GROUP BY modo").fetchall())
        return {"total": total, "por_tipo": por_tipo, "por_modo": por_modo}
