"""Cliente mínimo de la API de Gemini (REST) con function calling.

Se usa httpx directo en vez del SDK para que el flujo sea visible y fácil de
probar con un transporte simulado (ver tests/test_llm.py).
"""
from __future__ import annotations

from typing import Any, Callable

import httpx

URL = "https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
MAX_VUELTAS = 3


class ErrorLLM(RuntimeError):
    """El modelo no respondió (cuota, timeout, error de red o respuesta vacía)."""


class ClienteGemini:
    def __init__(self, api_key: str, modelo: str, timeout_s: float = 20, transporte: httpx.BaseTransport | None = None):
        self.modelo = modelo
        self._http = httpx.Client(
            timeout=timeout_s,
            headers={"x-goog-api-key": api_key, "content-type": "application/json"},
            transport=transporte,
        )

    def _generar(self, cuerpo: dict[str, Any]) -> dict[str, Any]:
        try:
            r = self._http.post(URL.format(modelo=self.modelo), json=cuerpo)
        except httpx.TimeoutException as e:
            raise ErrorLLM("el modelo tardó demasiado en responder") from e
        except httpx.HTTPError as e:
            raise ErrorLLM(f"error de red: {e.__class__.__name__}") from e
        if r.status_code == 429:
            raise ErrorLLM("se agotó la cuota gratuita del modelo")
        if r.status_code >= 400:
            raise ErrorLLM(f"el modelo respondió con error HTTP {r.status_code}")
        return r.json()

    def conversar(
        self,
        instruccion_sistema: str,
        mensaje: str,
        declaraciones: list[dict[str, Any]],
        ejecutar_herramienta: Callable[[str, dict[str, Any]], dict[str, Any]],
    ) -> tuple[str, list[tuple[str, dict, dict]]]:
        """Devuelve el texto final y la lista de llamadas a herramientas (nombre, args, resultado)."""
        contenidos: list[dict[str, Any]] = [{"role": "user", "parts": [{"text": mensaje}]}]
        llamadas: list[tuple[str, dict, dict]] = []
        for _ in range(MAX_VUELTAS):
            datos = self._generar(
                {
                    "systemInstruction": {"parts": [{"text": instruccion_sistema}]},
                    "contents": contenidos,
                    "tools": [{"functionDeclarations": declaraciones}],
                    "generationConfig": {"temperature": 0.1, "maxOutputTokens": 600},
                }
            )
            candidatos = datos.get("candidates") or []
            if not candidatos or "content" not in candidatos[0]:
                raise ErrorLLM("respuesta vacía del modelo")
            contenido = candidatos[0]["content"]
            partes = contenido.get("parts", [])
            pedidas = [p["functionCall"] for p in partes if "functionCall" in p]
            if not pedidas:
                texto = "".join(p.get("text", "") for p in partes if not p.get("thought")).strip()
                if not texto:
                    raise ErrorLLM("el modelo no entregó texto")
                return texto, llamadas
            # Se devuelve el contenido del modelo tal cual (conserva las firmas de razonamiento).
            contenidos.append(contenido)
            respuestas = []
            for fc in pedidas:
                nombre, args = fc.get("name", ""), fc.get("args") or {}
                try:
                    resultado = ejecutar_herramienta(nombre, args)
                except ValueError as e:
                    resultado = {"error": str(e)}
                llamadas.append((nombre, args, resultado))
                respuestas.append({"functionResponse": {"name": nombre, "response": {"resultado": resultado}}})
            contenidos.append({"role": "user", "parts": respuestas})
        raise ErrorLLM("el modelo no cerró la respuesta tras varias llamadas a herramientas")
