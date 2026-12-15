"""Contrato de la API: entradas validadas y respuesta estructurada."""
from typing import Any, Literal

from pydantic import BaseModel, Field


class Pregunta(BaseModel):
    pregunta: str = Field(..., min_length=3, description="Pregunta en lenguaje natural sobre la beca")


class Fuente(BaseModel):
    id: str
    numeral: str
    titulo: str
    extracto: str
    fuente: str
    url: str
    puntaje: float


class HerramientaUsada(BaseModel):
    nombre: str
    argumentos: dict[str, Any]
    resultado: dict[str, Any]


class Respuesta(BaseModel):
    respuesta: str
    tipo: Literal["respuesta", "abstencion"]
    modo: Literal["llm", "extractivo"]
    confianza: Literal["alta", "media", "baja"]
    citas: list[str] = Field(description="IDs de secciones que sustentan la respuesta")
    fuentes: list[Fuente] = Field(description="Fragmentos recuperados, en orden de relevancia")
    herramienta: HerramientaUsada | None = None
    aviso: str | None = None
    latencia_ms: int


class EntradaRequisitos(BaseModel):
    edad: int = Field(..., ge=0, le=120)
    nacionalidad: Literal["chilena", "extranjera_con_permanencia_definitiva", "extranjera_sin_permanencia_definitiva"]
    formacion: Literal["titulo_informatica_o_afin", "titulo_otra_carrera", "sin_titulo"]
    anos_experiencia_programacion: float = Field(..., ge=0, le=60)
    deudor_pension_alimentos: bool = False
