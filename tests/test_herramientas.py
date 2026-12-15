import pytest

from app.herramientas import ErrorHerramienta, calcular_asistencia, calcular_plazo_matricula, ejecutar, verificar_requisitos


def test_plazo_salta_fin_de_semana_y_navidad():
    r = calcular_plazo_matricula("2026-12-21")  # lunes
    assert r["fecha_limite"] == "29-12-2026"
    assert r["feriados_saltados"] == ["25-12-2026"]


def test_plazo_fuera_de_ventana_se_niega():
    with pytest.raises(ErrorHerramienta):
        calcular_plazo_matricula("2028-05-02")


def test_asistencia_limite_75():
    assert calcular_asistencia(105)["cumple_minimo_75"] is True
    assert calcular_asistencia(104)["cumple_minimo_75"] is False


def test_asistencia_descuenta_justificadas_con_tope():
    r = calcular_asistencia(80, horas_justificadas=40)  # tope 25% = 35 h
    assert r["horas_justificadas_consideradas"] == 35
    assert r["porcentaje_asistencia"] == round(80 / 105 * 100, 1)


def test_requisitos_sin_titulo_con_experiencia_advierte_diferencia_de_fuentes():
    r = verificar_requisitos(45, "chilena", "sin_titulo", 4)
    assert r["cumple"] is True
    assert any("difieren" in a for a in r["advertencias"])


def test_requisitos_falla_por_experiencia_y_por_registro_de_deudores():
    assert verificar_requisitos(30, "chilena", "titulo_otra_carrera", 2)["cumple"] is False
    assert verificar_requisitos(30, "chilena", "titulo_informatica_o_afin", 0, True)["cumple"] is False


def test_ejecutar_rechaza_herramienta_desconocida():
    with pytest.raises(ErrorHerramienta):
        ejecutar("borrar_todo", {})
