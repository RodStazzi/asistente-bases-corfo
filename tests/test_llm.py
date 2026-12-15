"""Prueba el flujo de function calling con un servidor de Gemini simulado."""
import json

import httpx

from app.agente import responder
from app.config import cargar_config
from app.llm import ClienteGemini

CFG = cargar_config()


def cliente_simulado(respuestas):
    cola = list(respuestas)
    pedidos = []

    def manejar(request: httpx.Request) -> httpx.Response:
        pedidos.append(json.loads(request.content))
        estado, cuerpo = cola.pop(0)
        return httpx.Response(estado, json=cuerpo)

    return ClienteGemini("clave-falsa", "modelo-prueba", transporte=httpx.MockTransport(manejar)), pedidos


def texto(t):
    return {"candidates": [{"content": {"role": "model", "parts": [{"text": t}]}}]}


def test_llamada_a_herramienta_y_validacion_de_citas():
    llamada = {"candidates": [{"content": {"role": "model", "parts": [
        {"functionCall": {"name": "calcular_plazo_matricula", "args": {"fecha_aviso": "2026-12-21"}}}]}}]}
    cliente, pedidos = cliente_simulado([(200, llamada), (200, texto("Vence el 29-12-2026 [sec-17] [sec-99]."))])
    r = responder("Si me avisan el 21 de diciembre, ¿hasta cuándo pago la matrícula?", CFG, cliente)
    assert r.modo == "llm"
    assert r.herramienta.nombre == "calcular_plazo_matricula"
    assert r.herramienta.resultado["fecha_limite"] == "29-12-2026"
    assert r.citas == ["sec-17"]            # la cita inventada se descarta
    assert "[sec-99]" not in r.respuesta
    # El segundo pedido devuelve el resultado de la herramienta al modelo.
    assert "functionResponse" in pedidos[1]["contents"][-1]["parts"][0]


def test_cuota_agotada_cae_a_modo_extractivo():
    cliente, _ = cliente_simulado([(429, {"error": {"message": "quota"}})])
    r = responder("¿Cuántos cupos hay?", CFG, cliente)
    assert r.modo == "extractivo"
    assert "cuota" in r.aviso
    assert r.citas == ["sec-09"]


def test_respuesta_sin_citas_se_convierte_en_abstencion():
    cliente, _ = cliente_simulado([(200, texto("Hay muchos cupos, tranquilo."))])
    r = responder("¿Cuántos cupos hay?", CFG, cliente)
    assert r.tipo == "abstencion"


def test_pregunta_ajena_no_llama_al_modelo():
    cliente, pedidos = cliente_simulado([])
    r = responder("¿Cuál es la capital de Francia?", CFG, cliente)
    assert r.tipo == "abstencion" and pedidos == []


def test_si_el_modelo_no_usa_la_herramienta_se_calcula_con_reglas():
    cliente, _ = cliente_simulado([(200, texto("No consta en las fuentes cargadas."))])
    r = responder("Si el correo de matrícula me llega el 21 de diciembre, ¿hasta cuándo puedo pagar?", CFG, cliente)
    assert r.herramienta.nombre == "calcular_plazo_matricula"
    assert "29-12-2026" in r.respuesta and r.citas == ["sec-17"]
    assert "reglas fijas" in r.aviso


def test_herramienta_sin_citas_recibe_las_de_la_regla():
    llamada = {"candidates": [{"content": {"role": "model", "parts": [
        {"functionCall": {"name": "calcular_asistencia", "args": {"horas_asistidas": 100}}}]}}]}
    cliente, _ = cliente_simulado([(200, llamada), (200, texto("Tendrías 71,4% de asistencia, bajo el mínimo."))])
    r = responder("Si falto 40 horas al curso, ¿apruebo por asistencia?", CFG, cliente)
    assert r.modo == "llm" and r.citas == ["sec-09", "sec-22"]
    assert r.respuesta.endswith("[sec-09] [sec-22]")


def test_seccion_desactualizada_va_con_su_reemplazo():
    cliente, pedidos = cliente_simulado([(200, texto("Cierra el 15/12/2026 a las 15:00 [web-02]."))])
    r = responder("¿Hasta cuándo puedo postular?", CFG, cliente)
    enviado = pedidos[0]["contents"][0]["parts"][0]["text"]
    assert "[web-02]" in enviado and "DESACTUALIZADA" in enviado
    assert r.citas == ["web-02"]
