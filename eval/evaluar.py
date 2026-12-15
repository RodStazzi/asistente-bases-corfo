"""Evalúa el asistente contra casos fijos y escribe eval/resultados.md.

Uso:
    python -m eval.evaluar            # usa el modelo si GEMINI_API_KEY está definida
    python -m eval.evaluar --sin-llm  # fuerza el modo extractivo (sin red)

Un caso aprueba si: el tipo (respuesta/abstención) es el esperado, cita al menos
una sección esperada, usa la herramienta esperada y contiene los textos clave.
"""
from __future__ import annotations

import argparse
import json
import statistics
from datetime import datetime
from pathlib import Path

from app.agente import responder
from app.config import cargar_config
from app.llm import ClienteGemini

CARPETA = Path(__file__).resolve().parent


def evaluar_caso(caso: dict, r) -> dict:
    chequeos = {"tipo": r.tipo == caso["tipo"]}
    if caso["tipo"] == "respuesta":
        chequeos["cita"] = any(c in r.citas for c in caso["citas"])
        if caso.get("contiene"):
            texto = r.respuesta.lower()
            chequeos["contenido"] = all(s.lower() in texto for s in caso["contiene"])
    if caso.get("herramienta") and r.modo == "extractivo":
        chequeos["herramienta"] = bool(r.herramienta and r.herramienta.nombre == caso["herramienta"])
    return chequeos


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sin-llm", action="store_true")
    args = ap.parse_args()
    cfg = cargar_config()
    cliente = None
    if cfg.llm_activo and not args.sin_llm:
        cliente = ClienteGemini(cfg.gemini_api_key, cfg.gemini_model, cfg.llm_timeout_s)
    casos = json.loads((CARPETA / "casos.json").read_text(encoding="utf-8"))

    filas, aprobados, latencias = [], 0, []
    por_categoria: dict[str, list[bool]] = {}
    for caso in casos:
        r = responder(caso["pregunta"], cfg, cliente)
        chequeos = evaluar_caso(caso, r)
        ok = all(chequeos.values())
        aprobados += ok
        latencias.append(r.latencia_ms)
        por_categoria.setdefault(caso["categoria"], []).append(ok)
        fallas = ", ".join(k for k, v in chequeos.items() if not v) or "—"
        filas.append(f"| {caso['id']} | {caso['pregunta']} | {r.tipo} | {', '.join(r.citas) or '—'} | "
                     f"{r.herramienta.nombre if r.herramienta else '—'} | {'✅' if ok else '❌'} | {fallas} |")
        print(f"{'OK ' if ok else 'FALLA'} {caso['id']} [{r.modo}] {caso['pregunta'][:60]} -> {r.tipo} {r.citas} {fallas}")

    modo = "llm (" + cfg.gemini_model + ")" if cliente else "extractivo (sin modelo)"
    resumen = [f"- **Total:** {aprobados}/{len(casos)} casos aprobados",
               *[f"- **{cat}:** {sum(v)}/{len(v)}" for cat, v in por_categoria.items()],
               f"- **Latencia mediana:** {int(statistics.median(latencias))} ms"]
    md = "\n".join([
        f"# Resultados de evaluación — modo {modo}",
        f"Ejecutado el {datetime.now():%d-%m-%Y %H:%M}.", "", *resumen, "",
        "| Caso | Pregunta | Tipo | Citas | Herramienta | OK | Falla en |", "|---|---|---|---|---|---|---|", *filas, "",
    ])
    sufijo = "llm" if cliente else "extractivo"
    (CARPETA / f"resultados_{sufijo}.md").write_text(md, encoding="utf-8")
    print("\n" + "\n".join(resumen))


if __name__ == "__main__":
    main()
