"""Pruebas del arreglo de tablas que se aplica después del render.

Se construye a mano el XML que escribe Quarto para una tabla con referencia
cruzada —tabla externa de una celda, título con dos `w:pPr`, celdas con dos
`w:jc`— porque es justo lo que el render no avisa.
"""
from __future__ import annotations

import pathlib

from docx import Document
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls, qn

from herramientas import docx_tablas as T

CELDA = ('<w:tc><w:tcPr/><w:p><w:pPr><w:pStyle w:val="Compact"/>'
         '<w:jc w:val="{col}"/><w:jc w:val="center"/></w:pPr>'
         '<w:r><w:t>{texto}</w:t></w:r></w:p></w:tc>')


def _tabla_quarto(n_filas: int = 3) -> str:
    filas = ['<w:tr><w:trPr><w:tblHeader w:val="on"/></w:trPr>'
             + CELDA.format(col="left", texto="Variable")
             + CELDA.format(col="right", texto="Valor") + "</w:tr>"]
    for i in range(n_filas):
        filas.append("<w:tr>" + CELDA.format(col="left", texto=f"fila {i}")
                     + CELDA.format(col="right", texto=str(i)) + "</w:tr>")
    interna = ('<w:tbl><w:tblPr><w:tblStyle w:val="Table"/></w:tblPr>'
               '<w:tblGrid><w:gridCol w:w="4000"/><w:gridCol w:w="4000"/></w:tblGrid>'
               + "".join(filas) + "</w:tbl>")
    return (f'<w:tbl {nsdecls("w")}><w:tblPr><w:tblStyle w:val="Table"/></w:tblPr>'
            '<w:tblGrid><w:gridCol w:w="8000"/></w:tblGrid><w:tr><w:tc><w:tcPr/>'
            '<w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:pPr><w:jc w:val="left"/>'
            '<w:spacing w:before="200"/><w:pStyle w:val="ImageCaption"/></w:pPr>'
            '<w:r><w:t>Tabla 1. Variables</w:t></w:r></w:p>'
            + interna + "<w:p/></w:tc></w:tr></w:tbl>")


def _docx(tmp_path: pathlib.Path) -> pathlib.Path:
    doc = Document()
    doc.add_paragraph("Texto antes de la tabla.")
    doc.element.body.insert(1, parse_xml(_tabla_quarto()))
    ruta = tmp_path / "con_tabla.docx"
    doc.save(str(ruta))
    return ruta


def _tablas(ruta: pathlib.Path):
    cuerpo = Document(str(ruta)).element.body
    externa = cuerpo.find(qn("w:tbl"))
    interna = next(t for t in externa.iter(qn("w:tbl")) if t is not externa)
    return externa, interna


def test_cada_celda_conserva_solo_la_alineacion_de_su_columna(tmp_path):
    ruta = _docx(tmp_path)
    T.arreglar(ruta)
    _, interna = _tablas(ruta)
    for tr in interna.findall(qn("w:tr")):
        valores = []
        for tc in tr.findall(qn("w:tc")):
            jcs = tc.find(qn("w:p")).find(qn("w:pPr")).findall(qn("w:jc"))
            assert len(jcs) == 1
            valores.append(jcs[0].get(qn("w:val")))
        assert valores == ["left", "right"]


def test_el_titulo_queda_con_un_solo_bloque_de_propiedades(tmp_path):
    ruta = _docx(tmp_path)
    T.arreglar(ruta)
    externa, _ = _tablas(ruta)
    titulo = externa.find(qn("w:tr")).find(qn("w:tc")).find(qn("w:p"))
    pprs = titulo.findall(qn("w:pPr"))
    assert len(pprs) == 1
    ppr = pprs[0]
    # Gana el segundo bloque, que trae el estilo, y el estilo va primero.
    assert ppr[0].tag == qn("w:pStyle")
    assert [j.get(qn("w:val")) for j in ppr.findall(qn("w:jc"))] == ["left"]
    # Y el título queda atado a la tabla que le sigue.
    assert ppr.find(qn("w:keepNext")) is not None


def test_las_filas_de_la_tabla_interna_no_se_parten_y_la_externa_si(tmp_path):
    ruta = _docx(tmp_path)
    cuenta = T.arreglar(ruta)
    externa, interna = _tablas(ruta)
    filas = interna.findall(qn("w:tr"))
    assert cuenta["filas_sin_partir"] == len(filas)
    for tr in filas:
        assert tr.find(qn("w:trPr")).find(qn("w:cantSplit")) is not None
    # cantSplit va antes de tblHeader, como pide el esquema.
    cabecera = filas[0].find(qn("w:trPr"))
    assert [T._local(h.tag) for h in cabecera] == ["cantSplit", "tblHeader"]
    fila_externa = externa.find(qn("w:tr"))
    trpr = fila_externa.find(qn("w:trPr"))
    assert trpr is None or trpr.find(qn("w:cantSplit")) is None


def test_aplicarlo_dos_veces_no_cambia_nada(tmp_path):
    ruta = _docx(tmp_path)
    T.arreglar(ruta)
    segunda = T.arreglar(ruta)
    assert segunda == {"pPr_fundidos": 0, "jc_duplicados": 0,
                       "filas_sin_partir": 0, "titulos_atados": 0}


def test_un_documento_sin_tablas_sale_intacto(tmp_path):
    doc = Document()
    doc.add_paragraph("Solo texto.")
    ruta = tmp_path / "sin_tablas.docx"
    doc.save(str(ruta))
    assert sum(T.arreglar(ruta).values()) == 0
    assert Document(str(ruta)).paragraphs[0].text == "Solo texto."
