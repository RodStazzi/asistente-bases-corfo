from fastapi.testclient import TestClient

from app.main import app

c = TestClient(app)


def test_health():
    assert c.get("/health").json()["estado"] == "ok"


def test_preguntar_devuelve_contrato_completo():
    r = c.post("/api/preguntar", json={"pregunta": "¿Cuántos cupos hay en total?"}).json()
    assert {"respuesta", "tipo", "modo", "confianza", "citas", "fuentes", "latencia_ms"} <= set(r)
    assert "388" in r["respuesta"] and r["citas"] == ["sec-09"]


def test_pregunta_demasiado_larga_o_vacia():
    assert c.post("/api/preguntar", json={"pregunta": "x" * 600}).status_code == 422
    assert c.post("/api/preguntar", json={"pregunta": ""}).status_code == 422


def test_requisitos_valida_entrada():
    assert c.post("/api/requisitos", json={"edad": 30, "nacionalidad": "marciana",
                                           "formacion": "sin_titulo", "anos_experiencia_programacion": 4}).status_code == 422


def test_consultas_requiere_api_key():
    assert c.get("/api/consultas").status_code == 401
    r = c.get("/api/consultas", headers={"X-API-Key": "clave-de-prueba"})
    assert r.status_code == 200 and r.json()["resumen"]["total"] >= 1
