"""Pruebas del arreglo de tablas que se aplica después del render.

Se construye a mano el XML que escribe Quarto para una tabla con referencia
cruzada —tabla externa de una celda con los marcadores de la referencia, título
con dos `w:pPr`, celdas con dos `w:jc` y un párrafo vacío al cierre— porque es
justo lo que el render no avisa.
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
            '<w:bookmarkStart w:id="7" w:name="tbl-variables"/>'
            '<w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:pPr><w:jc w:val="left"/>'
            '<w:spacing w:before="200"/><w:pStyle w:val="ImageCaption"/></w:pPr>'
            '<w:r><w:t>Tabla 1. Variables</w:t></w:r></w:p>'
            + interna + '<w:bookmarkEnd w:id="7"/><w:p/></w:tc></w:tr></w:tbl>')


def _figura_quarto() -> str:
    """La tabla de una celda con que pandoc envuelve una figura: sin tabla dentro."""
    return (f'<w:tbl {nsdecls("w")}><w:tblPr><w:tblStyle w:val="FigureTable"/>'
            '</w:tblPr><w:tblGrid><w:gridCol w:w="8000"/></w:tblGrid><w:tr><w:tc>'
            '<w:tcPr/><w:p><w:r><w:t>[imagen]</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>Figura 1. Serie</w:t></w:r></w:p></w:tc></w:tr></w:tbl>')


def _docx(tmp_path: pathlib.Path, despues: str | None = None) -> pathlib.Path:
    """Texto, la tabla de Quarto y, si se pide, un elemento justo detrás."""
    doc = Document()
    doc.add_paragraph("Texto antes de la tabla.")
    cuerpo = doc.element.body
    cuerpo.insert(1, parse_xml(_tabla_quarto()))
    if despues is not None:
        cuerpo.insert(2, parse_xml(despues))
    ruta = tmp_path / "con_tabla.docx"
    doc.save(str(ruta))
    return ruta


NOTA = (f'<w:p {nsdecls("w")}><w:r><w:t>Nota. Elaboración propia.</w:t></w:r>'
        '</w:p>')


def _hijos(ruta: pathlib.Path) -> list:
    return [h for h in Document(str(ruta)).element.body if h.tag != qn("w:sectPr")]


def _texto(elemento) -> str:
    return "".join(t.text or "" for t in elemento.iter(qn("w:t")))


def _tablas(ruta: pathlib.Path):
    """El título y la tabla de datos, ya en el cuerpo del documento."""
    hijos = _hijos(ruta)
    i = next(i for i, h in enumerate(hijos) if h.tag == qn("w:tbl"))
    titulo = next(h for h in reversed(hijos[:i]) if h.tag == qn("w:p"))
    return titulo, hijos[i]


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
    titulo, _ = _tablas(ruta)
    pprs = titulo.findall(qn("w:pPr"))
    assert len(pprs) == 1
    ppr = pprs[0]
    # Gana el segundo bloque, que trae el estilo, y el estilo va primero.
    assert ppr[0].tag == qn("w:pStyle")
    assert [j.get(qn("w:val")) for j in ppr.findall(qn("w:jc"))] == ["left"]
    # Y el título queda atado a la tabla que le sigue.
    assert ppr.find(qn("w:keepNext")) is not None


def test_las_filas_de_la_tabla_no_se_parten(tmp_path):
    ruta = _docx(tmp_path)
    cuenta = T.arreglar(ruta)
    _, interna = _tablas(ruta)
    filas = interna.findall(qn("w:tr"))
    assert cuenta["filas_sin_partir"] == len(filas)
    for tr in filas:
        assert tr.find(qn("w:trPr")).find(qn("w:cantSplit")) is not None
    # cantSplit va antes de tblHeader, como pide el esquema.
    cabecera = filas[0].find(qn("w:trPr"))
    assert [T._local(h.tag) for h in cabecera] == ["cantSplit", "tblHeader"]


def test_la_tabla_sale_del_contenedor_con_su_titulo_y_su_marcador(tmp_path):
    ruta = _docx(tmp_path, despues=NOTA)
    cuenta = T.arreglar(ruta)
    assert cuenta["tablas_desenvueltas"] == 1
    hijos = _hijos(ruta)
    assert [T._local(h.tag) for h in hijos] == [
        "p", "bookmarkStart", "p", "tbl", "bookmarkEnd", "p"]
    # Ninguna tabla queda dentro de otra.
    tabla = hijos[3]
    assert not any(t is not tabla for t in tabla.iter(qn("w:tbl")))
    assert len(tabla.findall(qn("w:tr"))) == 4
    # El marcador de la referencia cruzada abraza al título y a la tabla.
    assert hijos[1].get(qn("w:name")) == "tbl-variables"
    assert hijos[4].get(qn("w:id")) == hijos[1].get(qn("w:id"))
    # El párrafo vacío del cierre se fue: la nota va justo bajo la tabla.
    assert _texto(hijos[5]) == "Nota. Elaboración propia."


def test_el_parrafo_de_cierre_se_queda_si_detras_viene_otra_tabla(tmp_path):
    # Sin un párrafo en medio, Word funde las dos tablas en una.
    ruta = _docx(tmp_path, despues=_figura_quarto())
    T.arreglar(ruta)
    hijos = _hijos(ruta)
    assert [T._local(h.tag) for h in hijos] == [
        "p", "bookmarkStart", "p", "tbl", "bookmarkEnd", "p", "tbl"]
    assert _texto(hijos[5]) == ""


def test_el_parrafo_de_cierre_se_queda_al_final_del_documento(tmp_path):
    ruta = _docx(tmp_path)
    T.arreglar(ruta)
    assert T._local(_hijos(ruta)[-1].tag) == "p"


def test_la_tabla_de_una_figura_no_se_toca(tmp_path):
    doc = Document()
    doc.add_paragraph("Texto.")
    doc.element.body.insert(1, parse_xml(_figura_quarto()))
    ruta = tmp_path / "con_figura.docx"
    doc.save(str(ruta))
    cuenta = T.arreglar(ruta)
    assert cuenta["tablas_desenvueltas"] == 0
    hijos = _hijos(ruta)
    assert [T._local(h.tag) for h in hijos] == ["p", "tbl"]
    assert "Figura 1. Serie" in _texto(hijos[1])


def test_una_tabla_envuelta_dentro_de_una_celda_conserva_el_arreglo_viejo(tmp_path):
    # Fuera del cuerpo no se saca nada: una celda tiene que acabar en un
    # párrafo. El título igual queda atado a la tabla.
    contenedor = (f'<w:tbl {nsdecls("w")}><w:tblPr/><w:tblGrid><w:gridCol w:w="9000"/>'
                  '</w:tblGrid><w:tr><w:tc><w:tcPr/>' + _tabla_quarto()
                  .replace(f' {nsdecls("w")}', "", 1) + '<w:p/></w:tc><w:tc><w:tcPr/>'
                  '<w:p/></w:tc></w:tr></w:tbl>')
    doc = Document()
    doc.add_paragraph("Texto.")
    doc.element.body.insert(1, parse_xml(contenedor))
    ruta = tmp_path / "anidada.docx"
    doc.save(str(ruta))
    cuenta = T.arreglar(ruta)
    assert cuenta["tablas_desenvueltas"] == 0
    assert cuenta["titulos_atados"] == 1


def test_aplicarlo_dos_veces_no_cambia_nada(tmp_path):
    ruta = _docx(tmp_path)
    T.arreglar(ruta)
    segunda = T.arreglar(ruta)
    assert segunda == {"tablas_desenvueltas": 0, "pPr_fundidos": 0,
                       "jc_duplicados": 0, "filas_sin_partir": 0,
                       "titulos_atados": 0}


def test_un_documento_sin_tablas_sale_intacto(tmp_path):
    doc = Document()
    doc.add_paragraph("Solo texto.")
    ruta = tmp_path / "sin_tablas.docx"
    doc.save(str(ruta))
    assert sum(T.arreglar(ruta).values()) == 0
    assert Document(str(ruta)).paragraphs[0].text == "Solo texto."
