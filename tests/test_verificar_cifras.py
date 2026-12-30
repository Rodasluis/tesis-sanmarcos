"""Pruebas del verificador de cifras y de citas de participantes."""
from __future__ import annotations

from herramientas import verificar_cifras as V
from tests.conftest import escribir_capitulo, escribir_perfil


def _resultados(proyecto, contenido="metrica,valor\npib,3.4\ndesempleo,7.1\nn,1250\n"):
    (proyecto / "resultados").mkdir(parents=True, exist_ok=True)
    (proyecto / "resultados" / "tabla1.csv").write_text(contenido, encoding="utf8")


def test_cifra_a_mano_que_no_esta_en_resultados_es_error(proyecto):
    escribir_perfil(proyecto)
    _resultados(proyecto)
    escribir_capitulo(proyecto, "05_resultados",
                      "# Resultados\n\nEl PIB creció 9.9 % en el periodo.\n")
    inf = V.verificar(proyecto)
    errores = [h for h in inf.errores if h.codigo == "C03"]
    assert errores and "9.9" in errores[0].mensaje


def test_cifra_a_mano_que_si_esta_en_resultados_es_aviso(proyecto):
    escribir_perfil(proyecto)
    _resultados(proyecto)
    escribir_capitulo(proyecto, "05_resultados",
                      "# Resultados\n\nEl PIB creció 3.4 % en el periodo.\n")
    inf = V.verificar(proyecto)
    assert any(h.codigo == "C02" for h in inf.avisos)
    assert not any(h.codigo == "C03" for h in inf.errores)


def test_una_expresion_de_quarto_no_es_una_cifra_a_mano(proyecto):
    escribir_perfil(proyecto)
    _resultados(proyecto)
    escribir_capitulo(proyecto, "05_resultados",
                      "# Resultados\n\nEl PIB creció `{python} pib` % en el periodo.\n")
    inf = V.verificar(proyecto)
    assert not inf.hay_errores
    assert not any(h.codigo in ("C02", "C03") for h in inf.avisos)


def test_ignora_los_numeros_dentro_de_bloques_de_codigo(proyecto):
    escribir_perfil(proyecto)
    _resultados(proyecto)
    escribir_capitulo(proyecto, "05_resultados",
                      "# Resultados\n\n```python\nx = 99999\n```\n\nSin cifras aquí.\n")
    inf = V.verificar(proyecto)
    assert not any(h.codigo == "C03" for h in inf.errores)


def test_los_anios_no_se_confunden_con_datos(proyecto):
    escribir_perfil(proyecto)
    _resultados(proyecto)
    escribir_capitulo(proyecto, "05_resultados",
                      "# Resultados\n\nEntre 2019 y 2023 la tendencia se mantuvo.\n")
    inf = V.verificar(proyecto)
    assert not any(h.codigo == "C03" for h in inf.errores)


def test_la_numeracion_de_tablas_no_se_confunde_con_datos(proyecto):
    escribir_perfil(proyecto)
    _resultados(proyecto)
    escribir_capitulo(proyecto, "05_resultados",
                      "# Resultados\n\nSegún la tabla 2 y la figura 3, el patrón se repite.\n")
    inf = V.verificar(proyecto)
    assert not any(h.codigo == "C03" for h in inf.errores)


def test_avisa_si_resultados_esta_vacio(proyecto):
    escribir_perfil(proyecto)
    escribir_capitulo(proyecto, "05_resultados", "# Resultados\n\nTexto.\n")
    inf = V.verificar(proyecto)
    assert any(h.codigo == "C01" for h in inf.avisos)


def test_cita_de_participante_que_no_esta_en_la_transcripcion_es_error(proyecto):
    escribir_perfil(proyecto, enfoques_admitidos=["cualitativo"])
    (proyecto / "datos" / "crudos").mkdir(parents=True, exist_ok=True)
    (proyecto / "datos" / "crudos" / "e01.txt").write_text(
        "Entrevistadora: ¿cómo lo vivió? Participante: fue muy difícil al comienzo, "
        "pero luego nos organizamos.", encoding="utf8")
    escribir_capitulo(proyecto, "05_resultados", (
        "# Resultados\n\n"
        "> nunca recibimos ningún tipo de apoyo de la municipalidad (E-01)\n"))
    inf = V.verificar(proyecto)
    assert any(h.codigo == "C05" for h in inf.errores)


def test_cita_de_participante_que_si_esta_pasa(proyecto):
    escribir_perfil(proyecto, enfoques_admitidos=["cualitativo"])
    (proyecto / "datos" / "crudos").mkdir(parents=True, exist_ok=True)
    (proyecto / "datos" / "crudos" / "e01.txt").write_text(
        "Participante: fue muy difícil al comienzo, pero luego nos organizamos.",
        encoding="utf8")
    escribir_capitulo(proyecto, "05_resultados", (
        "# Resultados\n\n"
        "> fue muy difícil al comienzo, pero luego nos organizamos (E-01)\n"))
    inf = V.verificar(proyecto)
    assert not any(h.codigo == "C05" for h in inf.errores)


def test_citas_de_participantes_sin_transcripciones_es_error(proyecto):
    escribir_perfil(proyecto, enfoques_admitidos=["cualitativo"])
    escribir_capitulo(proyecto, "05_resultados",
                      "# Resultados\n\n> algo que alguien dijo alguna vez (P-3)\n")
    inf = V.verificar(proyecto)
    assert any(h.codigo == "C04" for h in inf.errores)


def test_sin_capitulos_no_falla(proyecto):
    escribir_perfil(proyecto)
    inf = V.verificar(proyecto)
    assert not inf.hay_errores


# --- falsos positivos que aparecieron al escribir los ejemplos -------------

def test_el_ancho_de_una_figura_no_es_una_cifra(proyecto):
    """`{#fig-x width=90%}` es cómo se dibuja la figura, no un dato."""
    escribir_perfil(proyecto)
    (proyecto / "resultados").mkdir(exist_ok=True)
    (proyecto / "resultados" / "r.csv").write_text("v\n1\n", encoding="utf8")
    escribir_capitulo(proyecto, "05-resultados",
                      "# Resultados\n\n"
                      "![Pie de figura.](../resultados/f.png){#fig-uno width=90%}\n")
    inf = V.verificar(proyecto)
    assert not inf.hay_errores, [h.como_linea() for h in inf.errores]


def test_la_numeracion_de_una_lista_no_es_una_cifra(proyecto):
    """El «1.» de «1. Primera hipótesis» enumera, no mide."""
    escribir_perfil(proyecto)
    (proyecto / "resultados").mkdir(exist_ok=True)
    (proyecto / "resultados" / "r.csv").write_text("v\n99\n", encoding="utf8")
    escribir_capitulo(proyecto, "05-resultados",
                      "# Resultados\n\n"
                      "1. Primera hipótesis sostenida.\n"
                      "2. Segunda hipótesis no sostenida.\n\n"
                      "| Hipótesis | Resultado |\n|---|---|\n"
                      "| 1. La primera | se sostiene |\n")
    inf = V.verificar(proyecto)
    assert not inf.hay_errores, [h.como_linea() for h in inf.errores]


def test_el_nivel_de_confianza_no_es_un_dato_del_analisis(proyecto):
    """El 95 de «intervalo al 95 %» es una convención, no un resultado."""
    escribir_perfil(proyecto)
    (proyecto / "resultados").mkdir(exist_ok=True)
    (proyecto / "resultados" / "r.csv").write_text("v\n0.34\n", encoding="utf8")
    escribir_capitulo(proyecto, "05-resultados",
                      "# Resultados\n\n"
                      "El intervalo de confianza al 95 % incluye el cero, "
                      "con p < 0.001 en la primera especificación.\n")
    inf = V.verificar(proyecto)
    assert not inf.hay_errores, [h.como_linea() for h in inf.errores]


def test_una_cifra_inventada_sigue_siendo_un_error(proyecto):
    """Los filtros anteriores no pueden abrir la puerta a lo que sí importa."""
    escribir_perfil(proyecto)
    (proyecto / "resultados").mkdir(exist_ok=True)
    (proyecto / "resultados" / "r.csv").write_text("v\n0.34\n", encoding="utf8")
    escribir_capitulo(proyecto, "05-resultados",
                      "# Resultados\n\nEl efecto estimado fue de 7.219 puntos.\n")
    inf = V.verificar(proyecto)
    assert inf.hay_errores
    assert any("7.219" in h.mensaje for h in inf.errores)


def _sin_cifras_a_mano(inf):
    return [h.como_linea() for h in inf.errores + inf.avisos if h.codigo in ("C02", "C03")]


def test_la_numeracion_de_pruebas_y_apartados_no_es_una_cifra(proyecto):
    """«prueba 10», «pruebas 7, 10 y 12» o «sección 12.5» ordenan el texto."""
    escribir_perfil(proyecto)
    _resultados(proyecto, "v\n7\n10\n12\n12.5\n3\n")
    escribir_capitulo(proyecto, "05-resultados",
                      "# Resultados\n\n"
                      "La prueba de robustez 10 cambia la variable. Sin contar las "
                      "pruebas 7, 10 y 12, el signo se mantiene (Anexo 1, sección 12.5), "
                      "y los modelos 1 a 3 coinciden.\n")
    inf = V.verificar(proyecto)
    assert not _sin_cifras_a_mano(inf), _sin_cifras_a_mano(inf)


def test_umbral_de_p_potencia_fecha_unidad_y_ruc_no_son_datos(proyecto):
    """Son decisiones del método o convenciones, no salidas del análisis."""
    escribir_perfil(proyecto)
    _resultados(proyecto, "v\n0.05\n80\n28\n100\n10\n")
    escribir_capitulo(proyecto, "05-resultados",
                      "# Resultados\n\n"
                      "La hipótesis se acepta si su valor *p* ajustado por Holm es "
                      "menor que 0.05. El efecto mínimo detectable con 80 % de potencia "
                      "es amplio. Desde el 28 de octubre de 2022 el valor se publica. "
                      "Coeficientes en puntos porcentuales (coeficiente × 100). "
                      "Oferta una persona natural con su RUC 10.\n")
    inf = V.verificar(proyecto)
    assert not _sin_cifras_a_mano(inf), _sin_cifras_a_mano(inf)


def test_formato_percentiles_ic_valor_nulo_formula_y_norma_no_son_datos(proyecto):
    """El nombre de un formulario, los percentiles de una descripción, el nivel de un
    intervalo, el valor nulo de una razón, las constantes de una fórmula y el número
    de una norma no salen del análisis."""
    escribir_perfil(proyecto)
    _resultados(proyecto, "v\n8\n25\n75\n95\n1\n100\n5\n2.5\n210\n")
    escribir_capitulo(proyecto, "05-resultados",
                      "# Resultados\n\n"
                      "La razón entre el monto del formato 8 y el monto viable es mayor. "
                      "La mediana y los percentiles 25 y 75 se reportan en la tabla. "
                      "El IC 95 % no incluye el cero. La hipótesis nula es que la razón "
                      "de riesgos es igual a 1; en la principal es menor que 1 y "
                      "estadísticamente distinta de 1, más lejos de 1 que en otras. "
                      "El límite superior del intervalo de confianza es menor que 1. "
                      "La diferencia es 100 × (exp(β) − 1). Se usa una prueba "
                      "bilateral al 5 %, que equivale a una prueba unilateral al 2.5 %. "
                      "El periodo del D. S. 210-2022-EF es corto.\n")
    inf = V.verificar(proyecto)
    assert not _sin_cifras_a_mano(inf), _sin_cifras_a_mano(inf)


def test_la_cifra_de_un_estudio_citado_no_se_busca_en_resultados(proyecto):
    """Una cifra de otro trabajo no puede estar en `resultados/`: la respalda su cita."""
    escribir_perfil(proyecto)
    _resultados(proyecto)
    escribir_capitulo(proyecto, "06-discusion",
                      "# Discusión\n\n"
                      "@pereira2021 encuentran un precio 17 % mayor en los contratos "
                      "del cártel. La accionista tenía el 50 % de las acciones "
                      "[@tce2024, p. 4].\n")
    inf = V.verificar(proyecto)
    assert not _sin_cifras_a_mano(inf), _sin_cifras_a_mano(inf)


def test_los_filtros_de_convenciones_no_ocultan_una_cifra_propia(proyecto):
    """Un 0.05, un 12, un 17 %, un 1, un 95 o un 8 propios, sin la convención al lado,
    siguen marcándose."""
    escribir_perfil(proyecto)
    _resultados(proyecto, "v\n0.05\n12\n1\n95\n8\n")
    escribir_capitulo(proyecto, "05-resultados",
                      "# Resultados\n\n"
                      "El coeficiente con tres postores es 0.05. Con dos postores hay "
                      "12 ítems. El precio es 17 % mayor. Desde el 28 de los ítems "
                      "ninguno cambia. El número de adendas es mayor que 1 en la "
                      "mitad. Hay 95 obras. El monto creció 8 % en el formato.\n")
    inf = V.verificar(proyecto)
    marcadas = _sin_cifras_a_mano(inf)
    for cifra in ("0.05", "12", "17", "28", "1", "95", "8"):
        assert any(f"cifra {cifra} " in m for m in marcadas), (cifra, marcadas)
