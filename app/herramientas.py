"""Herramientas deterministas: reglas y cálculos que no se le piden al modelo.

Cada función devuelve un dict serializable con el resultado y las secciones
del corpus que sustentan la regla (`fuentes`), para que la respuesta pueda citarlas.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Callable

HORAS_CURSO = 140
ASISTENCIA_MINIMA = 0.75
TOPE_JUSTIFICADAS = 0.25
DIAS_HABILES_MATRICULA = 5

# Feriados legales de Chile en la ventana de matrícula e inicio de clases.
# Fuera de esta ventana la herramienta se niega a calcular en vez de adivinar.
FERIADOS = {
    date(2026, 12, 8),   # Inmaculada Concepción
    date(2026, 12, 25),  # Navidad
    date(2027, 1, 1),    # Año Nuevo
    date(2027, 3, 26),   # Viernes Santo
}
VENTANA = (date(2026, 12, 1), date(2027, 4, 30))


class ErrorHerramienta(ValueError):
    """Argumentos inválidos o fuera del alcance de la herramienta."""


# --------------------------------------------------------------------------- requisitos
NACIONALIDADES = ("chilena", "extranjera_con_permanencia_definitiva", "extranjera_sin_permanencia_definitiva")
FORMACIONES = ("titulo_informatica_o_afin", "titulo_otra_carrera", "sin_titulo")


def verificar_requisitos(
    edad: int,
    nacionalidad: str,
    formacion: str,
    anos_experiencia_programacion: float,
    deudor_pension_alimentos: bool = False,
) -> dict[str, Any]:
    if nacionalidad not in NACIONALIDADES:
        raise ErrorHerramienta(f"nacionalidad debe ser una de {NACIONALIDADES}")
    if formacion not in FORMACIONES:
        raise ErrorHerramienta(f"formacion debe ser una de {FORMACIONES}")
    edad = int(edad)
    exp = float(anos_experiencia_programacion)
    if not 0 <= edad <= 120 or not 0 <= exp <= 60:
        raise ErrorHerramienta("edad o años de experiencia fuera de rango")

    criterios = []
    advertencias = []

    def criterio(nombre: str, cumple: bool, detalle: str, fuentes: list[str]) -> None:
        criterios.append({"criterio": nombre, "cumple": cumple, "detalle": detalle, "fuentes": fuentes})

    criterio("Edad", edad >= 18, f"Tiene {edad} años; se exige al menos 18 al postular.", ["sec-11", "web-01"])

    criterio(
        "Nacionalidad o residencia",
        nacionalidad != "extranjera_sin_permanencia_definitiva",
        "Se exige ser chileno/a o extranjero/a con permanencia definitiva.",
        ["sec-11"],
    )

    if formacion == "titulo_informatica_o_afin":
        criterio("Formación", True, "Título o licenciatura en informática o carrera afín.", ["sec-11", "web-01"])
    elif formacion == "titulo_otra_carrera":
        ok = exp >= 3
        criterio(
            "Formación",
            ok,
            f"Título en otra carrera: se exigen 3 años demostrables en desarrollo de software; declara {exp:g}.",
            ["sec-11"],
        )
    else:
        ok = exp >= 3
        criterio(
            "Formación",
            ok,
            f"Sin título: la página de la convocatoria acepta al menos 3 años de experiencia demostrable en programación; declara {exp:g}.",
            ["web-01"],
        )
        advertencias.append(
            "Las fuentes difieren: el procedimiento en PDF (numeral 6.1) solo menciona la vía de 3 años para quien tiene "
            "título de otra carrera, y la página de la convocatoria la abre a quien no cumple el requisito de título. "
            "Conviene confirmarlo con Corfo."
        )

    criterio(
        "Registro Nacional de Deudores de Pensiones de Alimentos",
        not deudor_pension_alimentos,
        "No pueden ser becarios quienes tengan inscripción vigente en ese registro.",
        ["sec-03", "sec-11"],
    )

    advertencias.append(
        "Además se exigen conocimientos previos de Python o JavaScript, APIs REST y JSON, manejo seguro de credenciales "
        "y bases de datos SQL/NoSQL; esta herramienta no los evalúa."
    )
    cumple = all(c["cumple"] for c in criterios)
    fuentes = sorted({f for c in criterios for f in c["fuentes"]})
    return {"cumple": cumple, "criterios": criterios, "advertencias": advertencias, "fuentes": fuentes}


# --------------------------------------------------------------------------- plazo de matrícula
def _es_habil(d: date) -> bool:
    return d.weekday() < 5 and d not in FERIADOS


def calcular_plazo_matricula(fecha_aviso: str) -> dict[str, Any]:
    try:
        inicio = date.fromisoformat(str(fecha_aviso))
    except ValueError as e:
        raise ErrorHerramienta("fecha_aviso debe tener formato AAAA-MM-DD") from e
    if not VENTANA[0] <= inicio <= VENTANA[1]:
        raise ErrorHerramienta(
            f"Solo tengo feriados cargados entre {VENTANA[0]:%d-%m-%Y} y {VENTANA[1]:%d-%m-%Y}; no calculo fuera de ese rango."
        )
    dias = []
    d = inicio
    while len(dias) < DIAS_HABILES_MATRICULA:
        d += timedelta(days=1)
        if _es_habil(d):
            dias.append(d)
    saltados = [f"{x:%d-%m-%Y}" for x in sorted(FERIADOS) if inicio < x < dias[-1]]
    return {
        "fecha_aviso": f"{inicio:%d-%m-%Y}",
        "fecha_limite": f"{dias[-1]:%d-%m-%Y}",
        "dias_habiles_contados": [f"{x:%d-%m-%Y}" for x in dias],
        "feriados_saltados": saltados,
        "supuesto": "Se cuenta desde el día hábil siguiente al envío del correo; días hábiles de lunes a viernes, sin feriados.",
        "fuentes": ["sec-17"],
    }


# --------------------------------------------------------------------------- asistencia
def calcular_asistencia(horas_asistidas: float, horas_justificadas: float = 0, horas_totales: float = HORAS_CURSO) -> dict[str, Any]:
    asistidas, justificadas, total = float(horas_asistidas), float(horas_justificadas), float(horas_totales)
    if total <= 0 or not 0 <= asistidas <= total or justificadas < 0 or asistidas + justificadas > total:
        raise ErrorHerramienta("Horas inconsistentes: asistidas + justificadas no puede superar el total.")
    tope = TOPE_JUSTIFICADAS * total
    justificadas_validas = min(justificadas, tope)
    base = total - justificadas_validas
    porcentaje = asistidas / base
    minimo_horas = ASISTENCIA_MINIMA * base
    return {
        "porcentaje_asistencia": round(porcentaje * 100, 1),
        "cumple_minimo_75": porcentaje >= ASISTENCIA_MINIMA,
        "horas_minimas_a_asistir": round(minimo_horas, 1),
        "horas_justificadas_consideradas": justificadas_validas,
        "nota": (
            "Las inasistencias justificadas no cuentan en el cálculo y no pueden superar el 25% de las horas."
            + (" Se excedió ese tope; el exceso se cuenta como inasistencia." if justificadas > tope else "")
        ),
        "fuentes": ["sec-09", "sec-22"],
    }


# --------------------------------------------------------------------------- registro para el agente
HERRAMIENTAS: dict[str, Callable[..., dict[str, Any]]] = {
    "verificar_requisitos": verificar_requisitos,
    "calcular_plazo_matricula": calcular_plazo_matricula,
    "calcular_asistencia": calcular_asistencia,
}

# Declaraciones en el formato de function calling de la API de Gemini.
DECLARACIONES = [
    {
        "name": "verificar_requisitos",
        "description": "Evalúa con reglas fijas si una persona cumple los requisitos de postulación a la beca. "
        "Úsala solo si la pregunta trae edad, nacionalidad, formación y años de experiencia.",
        "parameters": {
            "type": "object",
            "properties": {
                "edad": {"type": "integer"},
                "nacionalidad": {"type": "string", "enum": list(NACIONALIDADES)},
                "formacion": {"type": "string", "enum": list(FORMACIONES)},
                "anos_experiencia_programacion": {"type": "number"},
                "deudor_pension_alimentos": {"type": "boolean"},
            },
            "required": ["edad", "nacionalidad", "formacion", "anos_experiencia_programacion"],
        },
    },
    {
        "name": "calcular_plazo_matricula",
        "description": "Calcula la fecha límite para pagar la matrícula: 5 días hábiles desde el correo de aviso.",
        "parameters": {
            "type": "object",
            "properties": {"fecha_aviso": {"type": "string", "description": "Fecha del correo, formato AAAA-MM-DD"}},
            "required": ["fecha_aviso"],
        },
    },
    {
        "name": "calcular_asistencia",
        "description": "Calcula el porcentaje de asistencia de un curso de 140 horas y si cumple el mínimo de 75%.",
        "parameters": {
            "type": "object",
            "properties": {
                "horas_asistidas": {"type": "number"},
                "horas_justificadas": {"type": "number", "description": "Horas de inasistencia justificada"},
            },
            "required": ["horas_asistidas"],
        },
    },
]


def ejecutar(nombre: str, argumentos: dict[str, Any]) -> dict[str, Any]:
    if nombre not in HERRAMIENTAS:
        raise ErrorHerramienta(f"Herramienta desconocida: {nombre}")
    try:
        return HERRAMIENTAS[nombre](**argumentos)
    except TypeError as e:
        raise ErrorHerramienta(f"Argumentos inválidos para {nombre}: {e}") from e
