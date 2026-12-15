from app.buscador import buscar_secciones, es_relevante, tokenizar
from app.config import cargar_config

CORPUS = cargar_config().corpus_path


def ids(pregunta):
    return [r.seccion.id for r in buscar_secciones(pregunta, CORPUS)]


def test_tokenizar_normaliza_tildes_y_plurales():
    assert tokenizar("Matrículas") == tokenizar("matricula")
    assert tokenizar("renuncio") == tokenizar("renuncia")


def test_recupera_seccion_correcta():
    assert ids("¿Cuántos cupos hay?")[0] == "sec-09"
    assert ids("¿En qué horario son las clases?")[0] == "sec-07"
    assert "sec-21" in ids("¿Qué pasa si renuncio por enfermedad?")[:2]


def test_pregunta_ajena_no_es_relevante():
    assert not es_relevante(buscar_secciones("¿Cuál es la capital de Francia?", CORPUS))
