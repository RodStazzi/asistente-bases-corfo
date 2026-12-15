"""Evalúa el asistente contra casos fijos y escribe eval/resultados.md.

Uso:
    python -m eval.evaluar            # usa el modelo si GEMINI_API_KEY está definida
    python -m eval.evaluar --sin-llm  # fuerza el modo extractivo (sin red)

Un caso aprueba si: el tipo (respuesta/abstención) es el esperado, cita al menos
una sección esperada, usa la herramienta esperada y contiene los datos clave.
Cada dato clave puede ser un texto o una lista de variantes aceptadas
(por ejemplo ["15/12/2026", "15 de diciembre"]); se compara sin espacios ni mayúsculas.
"""
from __future__ import annotations

import argparse
import json
import statistics
import time
from datetime import datetime
from pathlib import Path

from app.agente import responder
from app.config import cargar_config
from app.llm import ClienteGemini

CARPETA = Path(__file__).resolve().parent


def _compacto(texto: str) -> str:
    return "".join(texto.lower().split())


def evaluar_caso(caso: dict, r) -> dict:
    chequeos = {"tipo": r.tipo == caso["tipo"]}
    if caso["tipo"] == "respuesta":
        chequeos["cita"] = any(c in r.citas for c in caso["citas"])
        if caso.get("contiene"):
            texto = _compacto(r.respuesta)
            chequeos["contenido"] = all(
                any(_compacto(v) in texto for v in (dato if isinstance(dato, list) else [dato]))
                for dato in caso["contiene"]
            )
    if caso.get("herramienta"):
        chequeos["herramienta"] = bool(r.herramienta and r.herramienta.nombre == caso["herramienta"])
    return chequeos


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sin-llm", action="store_true")
    ap.add_argument("--pausa", type=float, default=6.0,
                    help="segundos entre preguntas con modelo, para no chocar con la cuota por minuto")
    args = ap.parse_args()
    cfg = cargar_config()
    cliente = None
    if cfg.llm_activo and not args.sin_llm:
        cliente = ClienteGemini(cfg.gemini_api_key, cfg.gemini_model, cfg.llm_timeout_s)
    casos = json.loads((CARPETA / "casos.json").read_text(encoding="utf-8"))

    filas, aprobados, latencias = [], 0, []
    por_categoria: dict[str, list[bool]] = {}
    for i, caso in enumerate(casos):
        if cliente and i:
            time.sleep(args.pausa)
        r = responder(caso["pregunta"], cfg, cliente)
        chequeos = evaluar_caso(caso, r)
        ok = all(chequeos.values())
        aprobados += ok
        latencias.append(r.latencia_ms)
        por_categoria.setdefault(caso["categoria"], []).append(ok)
        fallas = ", ".join(k for k, v in chequeos.items() if not v) or "—"
        respuesta = " ".join(r.respuesta.split()).replace("|", "/")
        filas.append(f"| {caso['id']} | {caso['pregunta']} | {r.modo} | {', '.join(r.citas) or '—'} | "
                     f"{r.herramienta.nombre if r.herramienta else '—'} | {'✅' if ok else '❌'} | {fallas} | "
                     f"{respuesta[:220]}{'…' if len(respuesta) > 220 else ''} |")
        print(f"{'OK ' if ok else 'FALLA'} {caso['id']} [{r.modo}] {caso['pregunta'][:60]} -> {r.tipo} {r.citas} {fallas}")
        if r.aviso:
            print(f"      aviso: {r.aviso}")
        if not ok:
            print(f"      respuesta: {respuesta[:300]}")

    modo = "llm (" + cfg.gemini_model + ")" if cliente else "extractivo (sin modelo)"
    resumen = [f"- **Total:** {aprobados}/{len(casos)} casos aprobados",
               *[f"- **{cat}:** {sum(v)}/{len(v)}" for cat, v in por_categoria.items()],
               f"- **Latencia mediana:** {int(statistics.median(latencias))} ms"]
    md = "\n".join([
        f"# Resultados de evaluación — modo {modo}",
        f"Ejecutado el {datetime.now():%d-%m-%Y %H:%M}.", "", *resumen, "",
        "| Caso | Pregunta | Modo | Citas | Herramienta | OK | Falla en | Respuesta |",
        "|---|---|---|---|---|---|---|---|", *filas, "",
    ])
    sufijo = "llm" if cliente else "extractivo"
    (CARPETA / f"resultados_{sufijo}.md").write_text(md, encoding="utf-8")
    print("\n" + "\n".join(resumen))


if __name__ == "__main__":
    main()
