"""Búsqueda léxica BM25 sobre las secciones del procedimiento.

Con ~25 secciones no hace falta una base vectorial: BM25 es rápido,
explicable y no depende de ningún servicio externo. La API y el agente
solo conocen `buscar_secciones`; si mañana el corpus crece, se cambia
esta implementación (por ejemplo, por Postgres + pgvector) sin tocar nada más.
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache

STOPWORDS = set(
    """a al algo algun alguna algunas alguno algunos ante antes como con contra cual cuales cuando de del desde
    donde dos el ella ellas ellos en entre era es esa esas ese eso esos esta estas este esto estos fue ha hay
    la las le les lo los mas me mi mis mucho muy no nos o os otra otro para pero poco por porque que quien se
    sea segun ser si sin sobre su sus tambien tengo tiene tienen tu tus un una uno unos y ya yo puedo puede
    debo debe hacer hago cuanto cuanta cuantos cuantas cual cuales qué pasa sucede necesito quiero saber
    dice decir mi me favor hola""".split()
)

MIN_PUNTAJE = 3.0      # bajo esto, la mejor sección no es evidencia suficiente
MIN_COBERTURA = 0.34   # fracción de términos de la pregunta presentes en la mejor sección
PUNTAJE_ALTO = 7.0     # sobre esto, la recuperación es clara


def _sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def _raiz(tok: str) -> str:
    # Raíz simple para español: quita el plural y corta a 6 letras
    # ("renuncia"/"renuncio" -> "renunc", "seleccionados"/"selección" -> "selecc").
    if tok.endswith("es") and len(tok) > 5:
        tok = tok[:-2]
    elif tok.endswith("s") and len(tok) > 4:
        tok = tok[:-1]
    return tok[:6]


# Sinónimos del dominio: la gente no pregunta con las palabras de una resolución.
# Se agregan términos a la consulta; la cobertura se mide solo con los términos originales.
EXPANSIONES = [
    (r"\bdura\b|\bduracion|\bcuanto tiempo|\bcuantas horas", "duración horas cronológicas"),
    (r"\bhasta cuando\b|\bcierre|\bcierra|\bvence|\bplazo", "plazo cierre fecha postulaciones"),
    (r"\belig|\bescog|\bseleccionan|\bquien(es)? queda", "selección ranking orden priorización"),
    (r"\bcumplo\b|\bpuedo postular|\bexigen|\bpiden\b|\bsin titulo", "requisitos postulación título experiencia"),
    (r"\bcomputador|\bpc\b|\bnotebook|\binternet|\bequipo\b", "equipamiento computacional notebook conexión internet"),
    (r"\bfaltar|\bfalto\b|\bfalte\b|\bausencia", "inasistencias asistencia"),
    (r"\bcuesta|\bcosto|\bprecio|\bvalor\b", "matrícula cofinanciamiento pago"),
    (r"\bdocumento|\badjunt|\bpapeles", "documentación adjuntarse"),
    (r"\benferm|\bmedic", "licencia médica reposo"),
]


def tokenizar(texto: str) -> list[str]:
    texto = _sin_tildes(texto.lower())
    tokens = re.findall(r"[a-z0-9]+", texto)
    return [_raiz(t) for t in tokens if t not in STOPWORDS and len(t) > 1]


@dataclass(frozen=True)
class Seccion:
    id: str
    numeral: str
    titulo: str
    texto: str
    fuente: str
    url: str
    actualizada_por: str | None = None


@dataclass(frozen=True)
class Resultado:
    seccion: Seccion
    puntaje: float
    cobertura: float


class IndiceBM25:
    def __init__(self, secciones: list[Seccion], k1: float = 1.5, b: float = 0.75):
        self.secciones = secciones
        self.k1, self.b = k1, b
        # El título pesa doble: resume de qué trata la sección.
        self.docs = [tokenizar(f"{s.titulo} {s.titulo} {s.texto}") for s in secciones]
        self.tf = [Counter(d) for d in self.docs]
        self.largo_prom = sum(len(d) for d in self.docs) / len(self.docs)
        n = len(self.docs)
        df = Counter(t for d in self.docs for t in set(d))
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def buscar(self, consulta: str, k: int = 4) -> list[Resultado]:
        originales = list(dict.fromkeys(tokenizar(consulta)))
        if not originales:
            return []
        terminos = terminos_consulta(consulta)
        resultados = []
        for sec, tf, doc in zip(self.secciones, self.tf, self.docs):
            puntaje = 0.0
            for t in terminos:
                if t not in tf:
                    continue
                f = tf[t]
                norm = self.k1 * (1 - self.b + self.b * len(doc) / self.largo_prom)
                puntaje += self.idf[t] * f * (self.k1 + 1) / (f + norm)
            if puntaje > 0:
                cobertura = sum(1 for t in originales if t in tf) / len(originales)
                resultados.append(Resultado(sec, round(puntaje, 3), round(cobertura, 3)))
        resultados.sort(key=lambda r: r.puntaje, reverse=True)
        return resultados[:k]


def terminos_consulta(consulta: str) -> list[str]:
    """Términos de la consulta más los sinónimos del dominio que correspondan."""
    normal = _sin_tildes(consulta.lower())
    extra = " ".join(add for patron, add in EXPANSIONES if re.search(patron, normal))
    return list(dict.fromkeys(tokenizar(consulta) + tokenizar(extra)))


def cargar_secciones(ruta: str) -> list[Seccion]:
    campos = ("id", "numeral", "titulo", "texto", "fuente", "url", "actualizada_por")
    with open(ruta, encoding="utf-8") as f:
        return [Seccion(**{k: s.get(k) for k in campos}) for s in json.load(f)]


@lru_cache(maxsize=4)
def _indice(ruta: str) -> IndiceBM25:
    return IndiceBM25(cargar_secciones(ruta))


def buscar_secciones(consulta: str, ruta_corpus: str, k: int = 4) -> list[Resultado]:
    """Punto único de acceso a la recuperación."""
    return _indice(ruta_corpus).buscar(consulta, k)


def seccion_por_id(ruta_corpus: str, sid: str) -> Seccion | None:
    return next((s for s in _indice(ruta_corpus).secciones if s.id == sid), None)


def es_relevante(resultados: list[Resultado]) -> bool:
    if not resultados:
        return False
    mejor = resultados[0]
    return mejor.puntaje >= MIN_PUNTAJE and mejor.cobertura >= MIN_COBERTURA


def mejores_oraciones(consulta: str, texto: str, ruta_corpus: str, n: int = 2) -> str:
    """Devuelve las n oraciones del texto más afines a la consulta (ponderadas por IDF), en su orden original."""
    crudas = [o.strip() for o in re.split(r"(?<=[.;])\s+(?=[A-ZÁÉÍÓÚÑ•a-z0-9])", texto)]
    oraciones, titulo = [], ""
    for o in crudas:
        if o.isupper():          # encabezado como "7. PLAZOS Y FECHAS...": se une a la oración siguiente
            titulo += o + " "
            continue
        o, titulo = titulo + o, ""
        if len(o) > 25:
            oraciones.append(o)
    idf = _indice(ruta_corpus).idf
    terminos = set(terminos_consulta(consulta))
    puntuadas = [(sum(idf.get(t, 0) for t in terminos & set(tokenizar(o))), i, o) for i, o in enumerate(oraciones)]
    elegidas = sorted(sorted(puntuadas, key=lambda x: (-x[0], x[1]))[:n], key=lambda x: x[1])
    return " ".join(o for p, _, o in elegidas if p > 0) or (oraciones[0] if oraciones else texto[:300])
