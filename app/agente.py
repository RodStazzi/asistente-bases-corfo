"""Flujo del agente: recuperar -> (herramienta) -> redactar solo con ese contexto.

Barandas, en orden:
1. Si la búsqueda no encuentra evidencia y la pregunta no pide un cálculo, se abstiene
   sin llamar al modelo (no gasta cuota y no puede inventar).
2. Con modelo: function calling para reglas y cálculos; las citas se validan contra
   las secciones realmente entregadas.
3. Sin modelo o si falla (cuota, timeout): modo extractivo con las mismas fuentes.
"""
from __future__ import annotations

import re
import time
import unicodedata
from datetime import date

from . import herramientas
from .buscador import PUNTAJE_ALTO, Resultado, buscar_secciones, es_relevante, mejores_oraciones, seccion_por_id
from .config import Config
from .llm import ClienteGemini, ErrorLLM
from .schemas import Fuente, HerramientaUsada, Respuesta

ABSTENCION = "No consta en las fuentes cargadas. Revisa el sitio de Becas Capital Humano o consulta directamente a Corfo."
PATRON_CITA = re.compile(r"\[((?:sec|web)-\d{2})\]")

INSTRUCCION = """Eres un asistente NO oficial que responde preguntas sobre la beca Corfo "Desarrollador Fullstack de
Agentes Conversacionales de Sistemas de Inteligencia Artificial" (código 26PFC-303139).
Reglas:
- Responde SOLO con la información de los fragmentos entregados o de los resultados de herramientas.
- Después de cada afirmación, cita el id del fragmento entre corchetes, por ejemplo [sec-11].
- Si los fragmentos no contienen la respuesta, responde exactamente: "No consta en las fuentes cargadas."
- Para fechas límite de matrícula, porcentaje de asistencia o verificar requisitos con datos de la persona,
  llama a la herramienta correspondiente en vez de calcular tú. Si faltan datos para la herramienta, pídelos.
- Si el PDF (sec-xx) y la página web (web-xx) difieren, dilo y explica que la página web es más reciente.
- Responde en español, en máximo 120 palabras, sin inventar montos, fechas ni requisitos."""

PIDE_MONTO = re.compile(r"\bmonto|\bcuanto (cuesta|vale|sale|pagan|se paga)|\ben pesos\b|\bprecio|\bvalor de")
HAY_MONTO = re.compile(r"\$\s?\d|\d[\d.]*\s*(pesos|uf)\b", re.IGNORECASE)

MESES = {m: i for i, m in enumerate(
    "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(), 1)}


def _normalizar(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))


# --------------------------------------------------------------------------- router sin modelo
def _extraer_fecha(q: str) -> date | None:
    m = re.search(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{4}))?\b", q)
    if m:
        dia, mes, anio = int(m.group(1)), int(m.group(2)), m.group(3)
    else:
        m = re.search(r"\b(\d{1,2}) de (" + "|".join(MESES) + r")(?: de (\d{4}))?", q)
        if not m:
            return None
        dia, mes, anio = int(m.group(1)), MESES[m.group(2)], m.group(3)
    anio = int(anio) if anio else (2026 if mes == 12 else 2027)
    try:
        return date(anio, mes, dia)
    except ValueError:
        return None


def detectar_herramienta(pregunta: str) -> tuple[str, dict] | None:
    """Reglas simples para usar herramientas cuando no hay modelo disponible."""
    q = _normalizar(pregunta)
    if re.search(r"matricula|pagar|pago", q):
        fecha = _extraer_fecha(q)
        if fecha:
            return "calcular_plazo_matricula", {"fecha_aviso": fecha.isoformat()}
    if re.search(r"asist|falt", q):
        numeros = [float(n) for n in re.findall(r"\b(\d{1,3}(?:[.,]\d+)?)\s*(?:h\b|hrs?\b|horas)", q.replace(",", "."))]
        if numeros:
            just = numeros[1] if len(numeros) > 1 and "justific" in q else 0.0
            if "falt" in q:
                return "calcular_asistencia", {"horas_asistidas": max(herramientas.HORAS_CURSO - numeros[0], 0),
                                               "horas_justificadas": min(just, numeros[0])}
            return "calcular_asistencia", {"horas_asistidas": numeros[0], "horas_justificadas": just}
    if re.search(r"cumplo|requisit|puedo postular", q):
        args = _extraer_perfil(q)
        if args:
            return "verificar_requisitos", args
    return None


def _extraer_perfil(q: str) -> dict | None:
    """Saca edad, nacionalidad, formación y experiencia de una frase; si falta algo, no adivina."""
    exp = re.search(r"\b(\d{1,2}(?:[.,]\d)?) anos? (?:de experiencia|programando|como desarrollador|en desarrollo|trabajando)", q)
    edad = re.search(r"\b(\d{2}) anos\b(?! (?:de experiencia|programando|como desarrollador|en desarrollo|trabajando))", q)
    if "permanencia definitiva" in q:
        nac = "extranjera_con_permanencia_definitiva"
    elif "chilen" in q:
        nac = "chilena"
    else:
        nac = None
    if re.search(r"sin titulo|no tengo (un |ningun )?titulo", q):
        form = "sin_titulo"
    elif re.search(r"titulo .*(informatic|computacion|software|analista programador)|ingenier[oa] (civil )?(en )?informatic", q):
        form = "titulo_informatica_o_afin"
    elif "titulo" in q or "licenciatura" in q:
        form = "titulo_otra_carrera"
    else:
        form = None
    if not (exp and edad and nac and form):
        return None
    return {"edad": int(edad.group(1)), "nacionalidad": nac, "formacion": form,
            "anos_experiencia_programacion": float(exp.group(1).replace(",", "."))}


def _texto_herramienta(nombre: str, r: dict) -> str:
    if "error" in r:
        return f"No pude calcularlo: {r['error']}"
    if nombre == "calcular_plazo_matricula":
        extra = f" (se saltó el feriado {', '.join(r['feriados_saltados'])})" if r["feriados_saltados"] else ""
        return (f"Si el correo de matrícula llega el {r['fecha_aviso']}, el plazo de 5 días hábiles vence el "
                f"{r['fecha_limite']}{extra}. Si no pagas a tiempo, se entiende como renuncia y corre la lista de espera [sec-17].")
    if nombre == "calcular_asistencia":
        estado = "cumples" if r["cumple_minimo_75"] else "no cumples"
        return (f"Tu asistencia sería {r['porcentaje_asistencia']}%, así que {estado} el mínimo de 75% [sec-09]. "
                f"{r['nota']} [sec-22]")
    if nombre == "verificar_requisitos":
        fallas = [c["criterio"] for c in r["criterios"] if not c["cumple"]]
        base = "Según las reglas cargadas, cumples los requisitos revisados" if r["cumple"] else \
            f"Según las reglas cargadas, no cumples: {', '.join(fallas)}"
        return base + " " + " ".join(f"[{f}]" for f in r["fuentes"]) + ". " + " ".join(r["advertencias"])
    return str(r)


# --------------------------------------------------------------------------- piezas comunes
def _fuente(res: Resultado, pregunta: str, ruta: str) -> Fuente:
    s = res.seccion
    return Fuente(id=s.id, numeral=s.numeral, titulo=s.titulo, extracto=mejores_oraciones(pregunta, s.texto, ruta),
                  fuente=s.fuente, url=s.url, puntaje=res.puntaje)


def _agregar_fuentes_herramienta(fuentes: list[Fuente], ids: list[str], cfg: Config, pregunta: str = "") -> None:
    presentes = {f.id for f in fuentes}
    for sid in ids:
        s = seccion_por_id(cfg.corpus_path, sid)
        if s and sid not in presentes:
            fuentes.append(Fuente(id=s.id, numeral=s.numeral, titulo=s.titulo, extracto=mejores_oraciones(pregunta, s.texto, cfg.corpus_path),
                                  fuente=s.fuente, url=s.url, puntaje=0.0))
            presentes.add(sid)


# Secciones que respaldan cada herramienta: se entregan al modelo aunque la búsqueda no las priorice.
FUENTES_HERRAMIENTA = {
    "calcular_plazo_matricula": ["sec-17"],
    "calcular_asistencia": ["sec-09", "sec-22"],
    "verificar_requisitos": ["sec-11", "web-01"],
}


def _secciones_contexto(resultados: list[Resultado], relevante: bool, intento: tuple | None, cfg: Config) -> list:
    """Recuperadas + las que las actualizan + las que respaldan la herramienta detectada, sin repetir."""
    ids = [r.seccion.id for r in resultados] if relevante else []
    for sid in list(ids):
        sec = seccion_por_id(cfg.corpus_path, sid)
        if sec and sec.actualizada_por:
            ids.append(sec.actualizada_por)
    if intento:
        ids += FUENTES_HERRAMIENTA.get(intento[0], [])
    vistos = list(dict.fromkeys(ids))
    return [s for s in (seccion_por_id(cfg.corpus_path, i) for i in vistos) if s]


def _contexto(secciones: list) -> str:
    bloques = []
    for s in secciones:
        nota = f" [DESACTUALIZADA: usa el dato de {s.actualizada_por}]" if s.actualizada_por else ""
        bloques.append(f"[{s.id}] (numeral {s.numeral}) {s.titulo}{nota}: {s.texto}")
    return "\n\n".join(bloques)


def _confianza(tipo: str, herramienta: bool, resultados: list[Resultado], citas_validas: bool) -> str:
    if tipo == "abstencion":
        return "baja"
    if herramienta:
        return "alta"
    if resultados and resultados[0].puntaje >= PUNTAJE_ALTO and citas_validas:
        return "alta"
    return "media"


# --------------------------------------------------------------------------- flujo principal
def responder(pregunta: str, cfg: Config, cliente: ClienteGemini | None = None) -> Respuesta:
    t0 = time.perf_counter()
    pregunta = pregunta.strip()
    resultados = buscar_secciones(pregunta, cfg.corpus_path, k=4)
    relevante = es_relevante(resultados)
    intento = detectar_herramienta(pregunta)
    fuentes = [_fuente(r, pregunta, cfg.corpus_path) for r in resultados] if relevante else []
    ms = lambda: int((time.perf_counter() - t0) * 1000)  # noqa: E731

    if not relevante and intento is None:
        return Respuesta(respuesta=ABSTENCION, tipo="abstencion", modo="extractivo", confianza="baja",
                         citas=[], fuentes=[], latencia_ms=ms())
    if intento is None and PIDE_MONTO.search(_normalizar(pregunta)) and \
            not any(HAY_MONTO.search(r.seccion.texto) for r in resultados):
        # Pide una cifra de dinero y ninguna fuente trae una: mejor decirlo que aproximar.
        return Respuesta(respuesta="Las fuentes cargadas no indican montos en dinero para lo que preguntas. " + ABSTENCION,
                         tipo="abstencion", modo="extractivo", confianza="baja", citas=[], fuentes=[], latencia_ms=ms())

    aviso = None
    if cliente is not None:
        secciones = _secciones_contexto(resultados, relevante, intento, cfg)
        _agregar_fuentes_herramienta(fuentes, [x.id for x in secciones], cfg, pregunta)
        try:
            texto, llamadas = cliente.conversar(
                INSTRUCCION,
                f"Fragmentos:\n{_contexto(secciones)}\n\nPregunta: {pregunta}",
                herramientas.DECLARACIONES,
                herramientas.ejecutar,
            )
        except ErrorLLM as e:
            aviso = f"Modo extractivo: {e}. La respuesta muestra los fragmentos más relevantes sin redactar."
        else:
            usada = None
            if llamadas:
                nombre, args, res = llamadas[-1]
                usada = HerramientaUsada(nombre=nombre, argumentos=args, resultado=res)
                _agregar_fuentes_herramienta(fuentes, res.get("fuentes", []), cfg, pregunta)
            if intento and (usada is None or "error" in usada.resultado):
                # La pregunta pedía un cálculo y el modelo no lo hizo bien: se calcula con reglas fijas.
                aviso = "El modelo no usó la herramienta de cálculo; el resultado se obtuvo con reglas fijas."
            else:
                permitidas = {f.id for f in fuentes}
                citadas = list(dict.fromkeys(PATRON_CITA.findall(texto)))
                invalidas = [c for c in citadas if c not in permitidas]
                citas = [c for c in citadas if c in permitidas]
                if invalidas:
                    texto = PATRON_CITA.sub(lambda m: m.group(0) if m.group(1) in permitidas else "", texto)
                if usada is not None and not citas:
                    # El cálculo se respalda en las secciones de la regla aunque el modelo no las cite.
                    citas = [c for c in usada.resultado.get("fuentes", []) if c in permitidas]
                    texto = texto.rstrip() + " " + " ".join(f"[{c}]" for c in citas)
                tipo = "abstencion" if "no consta en las fuentes" in texto.lower() and not citas else "respuesta"
                if tipo == "respuesta" and not citas:
                    # Sin citas no hay trazabilidad: se rebaja a abstención.
                    texto, tipo = ABSTENCION, "abstencion"
                usadas_ids = set(citas)
                fuentes_resp = sorted(fuentes, key=lambda f: f.id not in usadas_ids) if tipo == "respuesta" else []
                return Respuesta(respuesta=texto, tipo=tipo, modo="llm",
                                 confianza=_confianza(tipo, usada is not None, resultados, not invalidas),
                                 citas=citas, fuentes=fuentes_resp, herramienta=usada, latencia_ms=ms())

    # ---- modo extractivo (sin modelo o con el modelo caído)
    if intento:
        nombre, args = intento
        try:
            res = herramientas.ejecutar(nombre, args)
        except herramientas.ErrorHerramienta as e:
            res = {"error": str(e), "fuentes": []}
        _agregar_fuentes_herramienta(fuentes, res.get("fuentes", []), cfg, pregunta)
        texto = _texto_herramienta(nombre, res)
        citas = list(dict.fromkeys(PATRON_CITA.findall(texto)))
        return Respuesta(respuesta=texto, tipo="respuesta", modo="extractivo", confianza="alta" if "error" not in res else "baja",
                         citas=citas, fuentes=fuentes, herramienta=HerramientaUsada(nombre=nombre, argumentos=args, resultado=res),
                         aviso=aviso, latencia_ms=ms())

    # La sección principal aporta hasta 3 oraciones; la segunda, 1, y solo si es casi tan relevante.
    principales = [(fuentes[0], 3)]
    if len(fuentes) > 1 and fuentes[1].puntaje >= 0.8 * fuentes[0].puntaje:
        principales.append((fuentes[1], 1))
    partes = []
    for f, n in principales:
        sec = seccion_por_id(cfg.corpus_path, f.id)
        extracto = mejores_oraciones(pregunta, sec.texto, cfg.corpus_path, n=n)
        nueva = seccion_por_id(cfg.corpus_path, sec.actualizada_por) if sec.actualizada_por else None
        if nueva:
            _agregar_fuentes_herramienta(fuentes, [nueva.id], cfg, pregunta)
            partes.append(f"Dato actualizado en la página de la convocatoria: {nueva.texto} [{nueva.id}] "
                          f"Este dato reemplaza lo que indica el PDF del procedimiento [{f.id}].")
        else:
            partes.append(f"{extracto} [{f.id}]")
    texto = " ".join(partes)
    return Respuesta(respuesta=texto, tipo="respuesta", modo="extractivo",
                     confianza=_confianza("respuesta", False, resultados, True),
                     citas=list(dict.fromkeys(PATRON_CITA.findall(texto))), fuentes=fuentes, aviso=aviso, latencia_ms=ms())
