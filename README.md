# Asistente de bases · Beca IA Corfo 2026 (no oficial)

Responde preguntas sobre el procedimiento de postulación del diplomado *Desarrollador Fullstack de Agentes Conversacionales de Sistemas de IA* (código 26PFC-303139). **Cada respuesta cita la sección exacta** de donde sale el dato. Si el documento no lo dice, el asistente lo reconoce en vez de inventar. Los cálculos (plazo de matrícula, asistencia, requisitos) los hace código Python determinista, no el modelo.

**Demo:** `https://asistente-bases-corfo.onrender.com` · **API:** `/docs`

## Cómo funciona

```
pregunta ──► BM25 sobre 25 secciones ──► ¿hay evidencia?
                                            │ no ──► abstención (sin llamar al modelo)
                                            ▼ sí
                         Gemini con function calling ◄──► herramientas Python
                                            │                (requisitos, plazo, asistencia)
                                            ▼
                         validación de citas ──► JSON: respuesta, citas, fuentes, confianza
                                            │
           si no hay clave, se agota la cuota o hay timeout ──► modo extractivo con las mismas fuentes
```

| Pieza | Archivo | Decisión |
|---|---|---|
| Corpus | `data/secciones.json` | 23 secciones del PDF + 2 de la página web. Generado por `scripts/construir_corpus.py`. |
| Búsqueda | `app/buscador.py` | BM25 propio + sinónimos del dominio. Todo pasa por `buscar_secciones()`. |
| Herramientas | `app/herramientas.py` | Reglas fijas con la sección que las respalda. Feriados cargados solo para dic-2026 a abr-2027; fuera de ese rango se niega a calcular. |
| Agente | `app/agente.py` | Barandas: abstención previa, citas validadas contra lo recuperado, respuesta sin citas se rebaja a abstención, pregunta por montos sin cifras en la fuente se rechaza. |
| LLM | `app/llm.py` | Cliente REST de Gemini con httpx, timeout y manejo de 429. |
| API | `app/main.py` | FastAPI con entradas validadas (Pydantic), límite por IP, `X-API-Key` para `/api/consultas`. |
| Registro | `app/registro.py` | SQLite con consultas parametrizadas + log JSON por stdout. |

**Corpus estático en JSON, sin base vectorial:** con 25 secciones, una base aparte no mejora la calidad y suma un servicio que vigilar. El paso natural es Postgres + pgvector cuando haya cientos de documentos o filtros por usuario. Solo habría que cambiar `buscar_secciones()`.

**Fuentes en conflicto:** el PDF fija el cierre el 07-12-2026 y solo admite la vía de 3 años de experiencia para quien tiene título de otra carrera. La página web amplía el cierre al 15-12-2026 y abre esa vía a quien no tiene título. El asistente muestra el dato actualizado y advierte la diferencia; no la esconde.

## Correr en local

Requiere Python 3.10 o superior. La app lee la clave desde un archivo `.env` en la raíz del proyecto (no se sube a GitHub).

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1      # si da error de permisos: Set-ExecutionPolicy -Scope Process Bypass
pip install -r requirements-dev.txt
copy .env.example .env             # luego edita .env y pega tu GEMINI_API_KEY
uvicorn app.main:app --reload      # abre http://localhost:8000
```

**macOS / Linux:**

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env               # luego edita .env y pega tu GEMINI_API_KEY
uvicorn app.main:app --reload
```

Pruebas y evaluación (con el entorno activado):

```bash
pytest                             # 19 pruebas, sin red ni clave
python -m eval.evaluar             # usa el modelo si .env tiene GEMINI_API_KEY
python -m eval.evaluar --sin-llm   # fuerza el modo extractivo
```

## Desplegar gratis en Render

1. Sube el repositorio a GitHub.
2. En Render: **New → Blueprint** y elige el repositorio (usa `render.yaml`).
3. Pega tu `GEMINI_API_KEY` de Google AI Studio cuando la pida. Revisa en AI Studio qué modelo tiene cuota gratuita y ajusta `GEMINI_MODEL` si hace falta.

El plan gratis duerme el servicio tras 15 minutos sin tráfico (la primera visita tarda cerca de un minuto) y su disco es efímero: el registro SQLite se borra al redesplegar. En el plan gratis de Gemini, Google puede usar las consultas para mejorar sus productos; aquí solo se envía texto público.

## Evaluación

`eval/casos.json` tiene 15 casos: 9 respondibles, 3 que requieren herramienta y 3 que no están en el texto. Un caso aprueba si el tipo de respuesta, la cita, la herramienta y los datos clave son correctos.

| Modo | Resultado |
|---|---|
| Extractivo (sin modelo) | 15/15 — ver `eval/resultados_extractivo.md` |
| LLM | pendiente: ejecutar `python -m eval.evaluar` con clave y agregar `eval/resultados_llm.md` |

Estos casos se usaron para ajustar los sinónimos y umbrales, así que miden que el sistema hace lo que se diseñó, no su generalización. Preguntas nuevas pueden fallar.

## Qué no hace todavía

- No tiene memoria de conversación: cada pregunta es independiente.
- No evalúa los conocimientos previos (Python, APIs, SQL), solo los requisitos formales.
- No tiene usuarios ni permisos; el límite por IP vive en memoria y se reinicia con el servicio.
- No reemplaza la información oficial de Corfo.
