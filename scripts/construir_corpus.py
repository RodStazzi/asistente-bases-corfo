"""Construye data/secciones.json a partir del texto del procedimiento Corfo.

Uso:
    pdftotext procedimiento-postulantes-ia-2026.pdf proc.txt
    python scripts/construir_corpus.py proc.txt data/secciones.json

Cada sección se corta entre dos frases de inicio conocidas del documento,
así el corpus es reproducible y cada fragmento conserva su numeral.
"""
import json
import re
import sys

FUENTE_PDF = {
    "fuente": "Procedimiento de inscripción para postulantes, código 26PFC-303139 (Corfo, 2026)",
    "url": "https://www.corfo.gob.cl/sites/becascapitalhumano/convocatoria/inteligencia-artificial-2026/",
}

# (id, numeral, título, frase con la que empieza la sección)
SECCIONES = [
    ("sec-01", "1 y 2", "Antecedentes y objetivo del procedimiento", "1. ANTECEDENTES."),
    ("sec-02", "3 a-c", "Definiciones: AOI, entidad experta y postulante", "3. DEFINICIONES."),
    ("sec-03", "3 d-e", "Definiciones: seleccionado/a y becario/a", "d. Seleccionada/o:"),
    ("sec-04", "3 f-i", "Definiciones: lista de espera, no seleccionado, grupo curso y egresado", "f. Postulantes en Lista de Espera:"),
    ("sec-05", "4", "Comunicación entre Corfo y los postulantes", "4. COMUNICACIÓN ENTRE CORFO"),
    ("sec-06", "5", "Descripción general del curso, modalidad y duración", "5. DESCRIPCIÓN GENERAL DEL CURSO."),
    ("sec-07", "5", "Horarios y evaluaciones diagnóstica y final", "Horarios: El curso que considera"),
    ("sec-08", "5", "Requerimientos de equipo y conexión", "Requerimientos: En consideración"),
    ("sec-09", "5", "Cupos y condiciones de aprobación", "Cupos: Se contemplan"),
    ("sec-10", "5", "Cambios en la programación del curso", "Importante:"),
    ("sec-11", "6.1", "Requisitos de postulación", "6. PROCESO DE POSTULACIÓN, SELECCIÓN Y MATRÍCULA."),
    ("sec-12", "6.1", "Documentación que se adjunta a la postulación", "Documentación que deberá adjuntarse"),
    ("sec-13", "6.2", "Proceso de postulación", "6.2. Proceso de Postulación."),
    ("sec-14", "6.2", "Adjuntos y formatos de documentos", "En caso de resultar seleccionado/a, el AOI podrá comprobar"),
    ("sec-15", "6.3 y 6.3.1", "Proceso de selección y revisión de requisitos", "6.3. Proceso de Selección."),
    ("sec-16", "6.3.2", "Selección final: ranking por orden de postulación y prioridades", "6.3.2 Proceso de selección final."),
    ("sec-17", "6.3.3 y 6.4", "Acreditación de requisitos y matrícula", "6.3.3 Proceso de acreditación"),
    ("sec-18", "6.5 y 6.6", "Desarrollo del curso y registro de asistencia", "6.5 Desarrollo del curso."),
    ("sec-19", "7", "Plazos y fechas de postulación, matrícula e inicio", "7. PLAZOS Y FECHAS DE POSTULACIÓN."),
    ("sec-20", "8.1", "Compromisos de los becarios", "8. OBLIGACIONES DE LOS/AS BECARIOS/AS."),
    ("sec-21", "8.2", "Renuncia a la beca", "8.2 Sobre renuncia a la beca."),
    ("sec-22", "8.3", "Inasistencias justificadas", "8.3 Sobre las inasistencias."),
    ("sec-23", "9 y 10", "Tratamiento de datos y otras disposiciones", "9. TRATAMIENTO DE DATOS."),
]
FIN = "2° PUBLÍQUESE"

# pdftotext desordena una línea del numeral 6.2; se corrige aquí, a la vista.
CORRECCIONES = [
    ("b. Leer/revisar todos los documentos adjuntos e https://www.corfo.gob.cl/sites/becascapitalhumano/.",
     "b. Leer/revisar todos los documentos adjuntos e instrucciones sobre la postulación en https://www.corfo.gob.cl/sites/becascapitalhumano/."),
    ("según corresponda. instrucciones sobre la postulación en", "según corresponda."),
]

# Segunda fuente: la página de la convocatoria, que corrige el plazo y agrega
# la vía de postulación por experiencia sin título. Texto transcrito el 11-12-2026.
SECCIONES_WEB = [
    {
        "id": "web-01",
        "numeral": "Requisitos (web)",
        "titulo": "Requisitos de postulación según la página de la convocatoria",
        "texto": (
            "Tener al menos 18 años cumplidos al momento de la postulación. "
            "Poseer título, certificado de licenciatura de una carrera profesional universitaria en informática "
            "o técnico de nivel superior en informática o carrera afín (por ejemplo: eléctricos, matemáticos, "
            "estadísticos, bioquímicos, civiles). "
            "Si no cumple con el requisito anterior, contar con experiencia demostrable en programación de, al menos 3 años. "
            "Se requieren conocimientos de Python o JavaScript, consumo de APIs REST y manejo de JSON, gestión segura "
            "de credenciales (archivos .env, variables de entorno) y manejo básico de bases de datos SQL y/o NoSQL."
        ),
        "fuente": "Página web de la convocatoria Inteligencia Artificial 2026 (Becas Capital Humano, Corfo), consultada el 11-12-2026",
        "url": "https://www.corfo.gob.cl/sites/becascapitalhumano/convocatoria/inteligencia-artificial-2026/",
    },
    {
        "id": "web-02",
        "numeral": "Plazos (web)",
        "titulo": "Plazo de postulación según la página de la convocatoria",
        "texto": (
            "Las postulaciones se abrieron el 01/12/2026 y cierran el 15/12/2026 a las 15:00 horas. "
            "La postulación se hace completando el formulario en línea y adjuntando la documentación requerida."
        ),
        "fuente": "Página web de la convocatoria Inteligencia Artificial 2026 (Becas Capital Humano, Corfo), consultada el 11-12-2026",
        "url": "https://www.corfo.gob.cl/sites/becascapitalhumano/convocatoria/inteligencia-artificial-2026/",
    },
]


# Secciones del PDF cuyo dato principal cambió según la página de la convocatoria.
ACTUALIZACIONES = {"sec-19": "web-02"}


def limpiar(texto: str) -> str:
    lineas = [l.strip().replace("\f", "") for l in texto.splitlines()]
    lineas = [l for l in lineas if l and not re.fullmatch(r"\d{1,2}", l)]  # números de página
    texto = " ".join(lineas)
    texto = re.sub(r"\s+", " ", texto)
    texto = texto.replace(" .", ".").replace(" ,", ",")
    return texto.strip()


def main(entrada: str, salida: str) -> None:
    crudo = open(entrada, encoding="utf-8").read()
    # El cuerpo del procedimiento empieza en el encabezado repetido de la página 2.
    inicio = crudo.index("PROCEDIMIENTO DE INSCRIPCIÓN PARA POSTULANTES\n")
    # Se limpia todo el cuerpo primero: pdftotext separa "1." de "ANTECEDENTES."
    cuerpo = limpiar(crudo[inicio:])
    for malo, bueno in CORRECCIONES:
        if malo not in cuerpo:
            raise SystemExit(f"Corrección no aplicable: {malo[:40]!r}")
        cuerpo = cuerpo.replace(malo, bueno)
    posiciones = []
    for sid, numeral, titulo, marca in SECCIONES:
        pos = cuerpo.find(marca)
        if pos < 0:
            raise SystemExit(f"No encontré el inicio de {sid}: {marca!r}")
        posiciones.append(pos)
    if posiciones != sorted(posiciones):
        raise SystemExit("Las secciones no están en orden; revisa las marcas.")
    fin = cuerpo.index(FIN)
    secciones = []
    for i, (sid, numeral, titulo, _) in enumerate(SECCIONES):
        hasta = posiciones[i + 1] if i + 1 < len(SECCIONES) else fin
        texto = cuerpo[posiciones[i]:hasta].strip()
        secciones.append({"id": sid, "numeral": numeral, "titulo": titulo, "texto": texto, **FUENTE_PDF})
    # El cierre del 07-12 del PDF fue extendido; la página web lo actualiza.
    for sec in secciones:
        sec["actualizada_por"] = ACTUALIZACIONES.get(sec["id"])
    for sec in SECCIONES_WEB:
        sec["actualizada_por"] = None
    secciones.extend(SECCIONES_WEB)
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(secciones, f, ensure_ascii=False, indent=2)
    print(f"{len(secciones)} secciones -> {salida}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
