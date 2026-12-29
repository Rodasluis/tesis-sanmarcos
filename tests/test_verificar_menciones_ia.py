"""verificar_menciones_ia: los documentos de la tesis no mencionan la IA (principio 5)."""
from __future__ import annotations

import yaml

from herramientas import verificar_menciones_ia as M
from tests.conftest import escribir_capitulo


def _codigos(inf):
    return [h.codigo for h in inf.hallazgos]


def test_un_capitulo_limpio_no_tiene_hallazgos(proyecto):
    escribir_capitulo(proyecto, "04-materiales-metodos",
                      "# Materiales y métodos\n\nEl plan se registró antes de estimar. "
                      "El valor crítico es 1.96 y el agente económico es la empresa. "
                      "La tesis se defiende ante el jurado.\n")
    inf = M.verificar(proyecto)
    assert inf.contexto["archivos_revisados"] == 1
    assert inf.hallazgos == []


def test_lo_propio_del_repositorio_es_error(proyecto):
    escribir_capitulo(proyecto, "91-anexos",
                      "# Anexos\n\n"
                      "Estado: revisado tras tres rondas del crítico de código.\n\n"
                      "Pruebas exploratorias que pidió el jurado simulado.\n\n"
                      "Aprobada por el tesista en la etapa de jurado.\n\n"
                      "Se generó con /redactar.\n")
    inf = M.verificar(proyecto)
    errores = [(h.codigo, h.linea) for h in inf.errores]
    assert ("M01", 3) in errores and ("M01", 5) in errores and ("M01", 7) in errores
    assert ("M01", 9) in errores
    assert not inf.avisos


def test_la_ruta_de_un_registro_de_decisiones_es_error_y_la_palabra_no(proyecto):
    escribir_capitulo(proyecto, "04-materiales-metodos",
                      "# Materiales y métodos\n\n"
                      "La especificación que anuncia el proyecto aprobado "
                      "(`decisiones/04_proyecto.json`).\n\n"
                      "Las decisiones sobre las hipótesis nulas siguen los criterios del plan.\n")
    inf = M.verificar(proyecto)
    assert [(h.codigo, h.linea) for h in inf.errores] == [("M01", 3)]
    assert not inf.avisos


def test_la_ia_en_general_es_aviso_porque_puede_ser_el_tema(proyecto):
    escribir_capitulo(proyecto, "02-revision-literatura",
                      "# Revisión de literatura\n\nLa inteligencia artificial en las "
                      "compras públicas.\n")
    inf = M.verificar(proyecto)
    assert _codigos(inf) == ["M02"]


def test_el_codigo_que_quita_una_mencion_no_es_una_mencion(proyecto):
    escribir_capitulo(proyecto, "91-anexos",
                      "# Anexos\n\n```{python}\n"
                      "CAMBIOS = [(\"que pidió el jurado simulado\",\n"
                      "            \"de la revisión final\")]\n"
                      "```\n\nTexto del anexo.\n")
    assert M.verificar(proyecto).hallazgos == []


def test_revisa_el_proyecto_y_la_sustentacion(proyecto):
    (proyecto / "proyecto").mkdir(exist_ok=True)
    (proyecto / "proyecto" / "01-planteamiento.qmd").write_text(
        "# Planteamiento\n\nRevisado por el critico-redaccion.\n", encoding="utf8")
    (proyecto / "sustentacion").mkdir(exist_ok=True)
    (proyecto / "sustentacion" / "guion.md").write_text(
        "Diapositiva 1. Preguntas del jurado simulado.\n", encoding="utf8")
    inf = M.verificar(proyecto)
    archivos = sorted(h.archivo.replace("\\", "/") for h in inf.errores)
    assert archivos == ["proyecto/01-planteamiento.qmd", "sustentacion/guion.md"]


def test_revisa_el_texto_de_los_entregables(proyecto):
    """Los .docx traen lo que los capítulos imprimen desde resultados/, como el plan
    que reproducen los anexos, y que no está en el .qmd."""
    from docx import Document

    destino = proyecto / "entregables" / "TEXTO"
    destino.mkdir(parents=True, exist_ok=True)
    doc = Document()
    doc.add_paragraph("Plan de análisis")
    tabla = doc.add_table(rows=1, cols=2)
    tabla.cell(0, 0).text = "analisis_12.py"
    tabla.cell(0, 1).text = "Pruebas que pidió el jurado simulado (etapa 7)."
    doc.save(str(destino / "Pérez Ana - Protocolo y Complemento X - 2026.docx"))
    inf = M.verificar(proyecto)
    assert _codigos(inf) == ["M01"]


def test_si_el_tesista_pidio_mencionar_la_ia_queda_como_informacion(proyecto):
    escribir_capitulo(proyecto, "04-materiales-metodos",
                      "# Materiales y métodos\n\nEl texto lo revisó el crítico de redacción.\n")
    (proyecto / "entregables").mkdir(exist_ok=True)
    (proyecto / "entregables" / "datos_de_entrega.yaml").write_text(
        yaml.safe_dump({"mencionar_ia": True}), encoding="utf8")
    inf = M.verificar(proyecto)
    assert _codigos(inf) == ["M03"] and not inf.hay_errores
