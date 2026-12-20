"""Pruebas de la numeración de páginas: romanos en preliminares, arábigos en el cuerpo.

Es el requisito de formato más caro de implementar (Anexo 2A de la RR 00744-R-20)
y el que más fácilmente se rompe en silencio, así que se prueba sobre documentos
reales construidos con python-docx.
"""
from __future__ import annotations

import pathlib

import pytest
from docx import Document
from docx.oxml.ns import qn

from herramientas import docx_numeracion as N


def _documento(tmp_path: pathlib.Path, inicio: str = "INTRODUCCIÓN") -> pathlib.Path:
    doc = Document()
    doc.add_heading("Tesis de prueba", 0)
    for titulo, cuerpo in (("Dedicatoria", "A quien corresponda."),
                           ("Resumen", "Resumen en español."),
                           ("Abstract", "Abstract in English.")):
        doc.add_heading(titulo, 1)
        doc.add_paragraph(cuerpo)
    doc.add_heading(inicio, 1)
    doc.add_paragraph("Aquí empieza el cuerpo.")
    doc.add_heading("REVISIÓN DE LITERATURA", 1)
    doc.add_paragraph("Segundo capítulo.")
    ruta = tmp_path / "tesis.docx"
    doc.save(str(ruta))
    return ruta


def test_crea_dos_secciones_con_los_formatos_correctos(tmp_path):
    ruta = _documento(tmp_path)
    N.aplicar(ruta)
    info = N.describir(ruta)
    assert info["secciones"] == 2
    prelim, cuerpo = info["detalle"]
    assert prelim["formato"] == "lowerRoman"
    assert prelim["inicio"] == "1"
    assert cuerpo["formato"] == "decimal"
    assert cuerpo["inicio"] == "1", "el cuerpo debe reiniciar en 1, no continuar"


def test_el_corte_cae_justo_antes_del_cuerpo(tmp_path):
    ruta = _documento(tmp_path)
    N.aplicar(ruta)
    doc = Document(str(ruta))
    corte = None
    for i, p in enumerate(doc.paragraphs):
        ppr = p._p.find(qn("w:pPr"))
        if ppr is not None and ppr.find(qn("w:sectPr")) is not None:
            corte = i
            break
    assert corte is not None, "no se insertó el salto de sección"
    assert doc.paragraphs[corte + 1].text.strip() == "INTRODUCCIÓN"
    textos_prelim = [p.text for p in doc.paragraphs[:corte + 1]]
    assert "Abstract in English." in textos_prelim
    assert "Aquí empieza el cuerpo." not in textos_prelim


def test_pone_el_numero_en_el_pie_por_defecto(tmp_path):
    ruta = _documento(tmp_path)
    N.aplicar(ruta)
    for d in N.describir(ruta)["detalle"]:
        assert d["campo_page_en_pie"], "falta el campo PAGE en el pie"


def test_puede_numerar_en_el_encabezado(tmp_path):
    """Letras exige el número en la esquina superior derecha."""
    ruta = _documento(tmp_path)
    N.aplicar(ruta, posicion="superior_derecha")
    for d in N.describir(ruta)["detalle"]:
        assert d["campo_page_en_encabezado"], "falta el campo PAGE en el encabezado"


def test_acepta_un_inicio_de_cuerpo_distinto(tmp_path):
    ruta = _documento(tmp_path, inicio="CAPÍTULO I. PROBLEMA DE INVESTIGACIÓN")
    N.aplicar(ruta, inicio_cuerpo="CAPÍTULO I")
    info = N.describir(ruta)
    assert info["secciones"] == 2


def test_falla_claro_si_no_encuentra_el_cuerpo(tmp_path):
    doc = Document()
    doc.add_heading("Solo preliminares", 1)
    doc.add_paragraph("Sin cuerpo.")
    ruta = tmp_path / "incompleto.docx"
    doc.save(str(ruta))
    with pytest.raises(N.SinInicioDeCuerpo):
        N.aplicar(ruta)


def test_falla_si_el_cuerpo_empieza_en_el_primer_parrafo(tmp_path):
    doc = Document()
    doc.add_heading("INTRODUCCIÓN", 1)
    doc.add_paragraph("Sin preliminares.")
    ruta = tmp_path / "sin_preliminares.docx"
    doc.save(str(ruta))
    with pytest.raises(N.SinInicioDeCuerpo, match="preliminares"):
        N.aplicar(ruta)


def test_no_modifica_el_original_si_se_pide_salida_aparte(tmp_path):
    ruta = _documento(tmp_path)
    antes = ruta.read_bytes()
    salida = tmp_path / "numerada.docx"
    N.aplicar(ruta, destino=salida)
    assert ruta.read_bytes() == antes
    assert N.describir(salida)["secciones"] == 2


def test_ignora_la_mencion_del_indice_y_usa_el_encabezado_real(tmp_path):
    """Si 'INTRODUCCIÓN' aparece antes como texto suelto, no debe cortar ahí."""
    doc = Document()
    doc.add_heading("Índice", 1)
    doc.add_paragraph("INTRODUCCIÓN")          # línea del índice, sin estilo de título
    doc.add_paragraph("REVISIÓN DE LITERATURA")
    doc.add_heading("Resumen", 1)
    doc.add_paragraph("Resumen.")
    doc.add_heading("INTRODUCCIÓN", 1)         # el cuerpo de verdad
    doc.add_paragraph("Cuerpo.")
    ruta = tmp_path / "con_indice.docx"
    doc.save(str(ruta))

    N.aplicar(ruta)
    d = Document(str(ruta))
    corte = next(i for i, p in enumerate(d.paragraphs)
                 if (p._p.find(qn("w:pPr")) is not None
                     and p._p.find(qn("w:pPr")).find(qn("w:sectPr")) is not None))
    assert d.paragraphs[corte + 1].style.name.startswith("Heading")
    assert d.paragraphs[corte].text == "Resumen."


def test_numeracion_continua_del_proyecto_oculta_el_numero_de_la_primera_pagina(tmp_path):
    """El proyecto no tiene preliminares: una sola sección, arábigos y primera página sin número."""
    doc = Document()
    doc.add_paragraph("Universidad Nacional Mayor de San Marcos")
    doc.add_heading("Introducción", 1)
    doc.add_paragraph("Cuerpo del proyecto.")
    ruta = tmp_path / "proyecto.docx"
    doc.save(str(ruta))
    N.numerar_continuo(ruta)
    leido = Document(str(ruta))
    assert len(leido.sections) == 1
    seccion = leido.sections[0]
    assert seccion.different_first_page_header_footer
    assert "PAGE" in seccion.footer._element.xml
    assert "PAGE" not in seccion.first_page_footer._element.xml
    pg = seccion._sectPr.find(qn("w:pgNumType"))
    assert pg is not None and pg.get(qn("w:fmt")) == "decimal"
    assert pg.get(qn("w:start")) is None


def test_una_pagina_horizontal_no_deja_secciones_sin_tamano_ni_margenes(tmp_path):
    """Quarto parte el documento al poner una página horizontal.

    Solo la última sección trae tamaño de página y márgenes.
    """
    from docx.enum.section import WD_ORIENT, WD_SECTION
    from docx.shared import Cm

    doc = Document()
    doc.sections[0].page_width, doc.sections[0].page_height = Cm(21), Cm(29.7)
    doc.sections[0].left_margin = Cm(3)
    doc.add_paragraph("Carátula")
    doc.add_paragraph("Cuerpo vertical")
    horizontal = doc.add_section(WD_SECTION.NEW_PAGE)
    horizontal.orientation = WD_ORIENT.LANDSCAPE
    horizontal.page_width, horizontal.page_height = Cm(29.7), Cm(21)
    doc.add_paragraph("Matriz")
    doc.add_section(WD_SECTION.NEW_PAGE)
    doc.add_paragraph("Anexo vertical")
    final = doc.sections[-1]
    final.page_width, final.page_height = Cm(21), Cm(29.7)
    final.left_margin = Cm(3)
    for seccion in doc.sections[:-1]:  # como las deja Quarto
        for nombre in (("w:pgMar",) if seccion.orientation == WD_ORIENT.LANDSCAPE
                       else ("w:pgSz", "w:pgMar")):
            el = seccion._sectPr.find(qn(nombre))
            if el is not None:
                seccion._sectPr.remove(el)
    ruta = tmp_path / "proyecto.docx"
    doc.save(str(ruta))

    assert N.completar_secciones(ruta) == 3
    N.numerar_continuo(ruta)
    leido = Document(str(ruta))
    primera, horizontal, ultima = leido.sections
    assert round(primera.page_width.cm, 1) == 21.0 and round(primera.left_margin.cm, 1) == 3.0
    assert horizontal.orientation == WD_ORIENT.LANDSCAPE
    assert round(horizontal.page_width.cm, 1) == 29.7 and horizontal.left_margin is not None
    assert primera.different_first_page_header_footer
    assert not horizontal.different_first_page_header_footer
    assert not ultima.different_first_page_header_footer
    for seccion in leido.sections:
        assert "PAGE" in seccion.footer._element.xml
        assert seccion._sectPr.find(qn("w:pgNumType")).get(qn("w:start")) is None


def test_con_mas_de_dos_secciones_solo_el_inicio_del_cuerpo_reinicia(tmp_path):
    """Una página horizontal en el cuerpo crea otra sección: no debe volver a 1."""
    from docx.enum.section import WD_SECTION

    doc = Document()
    doc.add_heading("Resumen", 1)
    doc.add_paragraph("Resumen en español.")
    doc.add_heading("INTRODUCCIÓN", 1)
    doc.add_paragraph("Cuerpo.")
    doc.add_section(WD_SECTION.NEW_PAGE)
    doc.add_paragraph("Tabla horizontal.")
    ruta = tmp_path / "tesis.docx"
    doc.save(str(ruta))
    N.aplicar(ruta)
    detalle = N.describir(ruta)["detalle"]
    assert [d["formato"] for d in detalle] == ["lowerRoman", "decimal", "decimal"]
    assert [d["inicio"] for d in detalle] == ["1", "1", None]


def test_numeracion_continua_en_romanos_para_el_complemento(tmp_path):
    """El archivo de Protocolo y Complemento no tiene cuerpo: va entero en romanos."""
    doc = Document()
    doc.add_paragraph("Carátula")
    doc.add_heading("Bibliografía", 1)
    ruta = tmp_path / "complemento.docx"
    doc.save(str(ruta))
    N.numerar_continuo(ruta, formato="lowerRoman")
    seccion = Document(str(ruta)).sections[0]
    assert seccion.different_first_page_header_footer
    assert "PAGE" in seccion.footer._element.xml
    pg = seccion._sectPr.find(qn("w:pgNumType"))
    assert pg.get(qn("w:fmt")) == "lowerRoman"


def test_numeracion_continua_puede_mostrar_el_numero_de_la_primera_pagina(tmp_path):
    doc = Document()
    doc.add_heading("INTRODUCCIÓN", 1)
    ruta = tmp_path / "desarrollo.docx"
    doc.save(str(ruta))
    N.numerar_continuo(ruta, ocultar_primera=False)
    seccion = Document(str(ruta)).sections[0]
    assert not seccion.different_first_page_header_footer
    assert "PAGE" in seccion.footer._element.xml
