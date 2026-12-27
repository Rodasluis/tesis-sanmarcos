"""Arregla tres defectos con que Quarto escribe las tablas en el .docx.

Se aplica después del render, sobre el `.docx` ya escrito, igual que
`docx_numeracion`. Ninguno de los tres lo avisa el render: el documento sale
sin error y las tablas quedan mal.

1. **Alineación doble en las celdas.** Cuando una tabla lleva referencia
   cruzada (`@tbl-…`), Quarto la envuelve en una tabla externa de una celda y a
   cada párrafo de la tabla interna le escribe dos `w:jc`: primero el de la
   columna, que pone pandoc, y después `center`. El esquema de OOXML admite uno
   solo; Word y LibreOffice se quedan con el último, y todas las celdas salen
   centradas aunque la columna diga otra cosa. Aquí se deja el primero, que es
   el que corresponde a la columna.
2. **Dos `w:pPr` en el título de la tabla.** El párrafo del título lleva dos
   bloques de propiedades: uno con `center` y otro con el estilo, el espaciado
   y `left`. También es inválido. Se funden en uno, y donde chocan gana el
   segundo, que es el que trae el estilo.
3. **Filas partidas entre dos páginas.** Ninguna fila lleva `w:cantSplit`, así
   que una celda de varias líneas puede quedar con la mitad en cada página. Se
   agrega a las filas de las tablas que no contienen otra tabla: si quedara
   una tabla externa (ver 4), su fila ocupa la tabla entera, y prohibir que se
   parta la sacaría de la página cuando la tabla es larga.
4. **La tabla externa de una celda.** Esa tabla con que Quarto envuelve el
   título y la tabla tiene una sola fila, y LibreOffice no parte una fila que
   contiene otra tabla: cuando la tabla no cabe en lo que queda de la página,
   la manda entera a la siguiente y deja la anterior casi vacía. Word sí la
   parte, así que el defecto solo aparece en el PDF. Aquí se saca el contenido
   de la celda al cuerpo del documento —el título, la tabla y los marcadores de
   la referencia cruzada, en el mismo orden— y se quita el párrafo vacío con
   que Quarto cierra la celda. La tabla queda igual de ancha y las referencias
   `@tbl-…` siguen llevando a ella.

Además, el título de una tabla se ata a la tabla (`w:keepNext`) para que no
quede solo al pie de una página. Con la tabla ya fuera del contenedor, Word y
LibreOffice la parten entre páginas como cualquier otra y repiten la fila de
encabezado.

Uso:
    uv run python -m herramientas.docx_tablas documento.docx
"""
from __future__ import annotations

import argparse
import copy
import pathlib
import sys

from docx import Document
from docx.oxml.ns import qn

#: Orden de los hijos de `w:pPr` según el esquema (CT_PPrBase y CT_PPr).
ORDEN_PPR = [
    "pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr",
    "widowControl", "numPr", "suppressLineNumbers", "pBdr", "shd", "tabs",
    "suppressAutoHyphens", "kinsoku", "wordWrap", "overflowPunct",
    "topLinePunct", "autoSpaceDE", "autoSpaceDN", "bidi", "adjustRightInd",
    "snapToGrid", "spacing", "ind", "contextualSpacing", "mirrorIndents",
    "suppressOverlap", "jc", "textDirection", "textAlignment",
    "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr", "sectPr",
    "pPrChange",
]
#: Hijos de `w:trPr` que el esquema pone después de `w:cantSplit`.
DESPUES_DE_CANTSPLIT = {qn(f"w:{t}") for t in (
    "trHeight", "tblHeader", "tblCellSpacing", "jc", "hidden", "ins", "del",
    "trPrChange")}


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _ordenar_ppr(ppr) -> None:
    rango = {n: i for i, n in enumerate(ORDEN_PPR)}
    hijos = list(ppr)
    hijos.sort(key=lambda h: rango.get(_local(h.tag), len(ORDEN_PPR)))
    for h in hijos:
        ppr.remove(h)
    for h in hijos:
        ppr.append(h)


def _fundir_pprs(p) -> bool:
    """Deja un solo `w:pPr` en el párrafo; en un choque gana el posterior."""
    pprs = p.findall(qn("w:pPr"))
    if len(pprs) < 2:
        return False
    destino = pprs[0]
    for otro in pprs[1:]:
        for hijo in list(otro):
            previo = destino.find(hijo.tag)
            if previo is not None:
                destino.remove(previo)
            destino.append(copy.deepcopy(hijo))
        p.remove(otro)
    _ordenar_ppr(destino)
    return True


def _una_alineacion(ppr) -> bool:
    """Deja el primer `w:jc` del bloque y quita los siguientes."""
    jcs = ppr.findall(qn("w:jc"))
    for sobrante in jcs[1:]:
        ppr.remove(sobrante)
    return len(jcs) > 1


def _no_partir(tr) -> bool:
    trpr = tr.find(qn("w:trPr"))
    if trpr is None:
        trpr = tr.makeelement(qn("w:trPr"), {})
        previo = tr.find(qn("w:tblPrEx"))
        tr.insert(0 if previo is None else list(tr).index(previo) + 1, trpr)
    if trpr.find(qn("w:cantSplit")) is not None:
        return False
    nuevo = trpr.makeelement(qn("w:cantSplit"), {})
    siguiente = next((h for h in trpr if h.tag in DESPUES_DE_CANTSPLIT), None)
    if siguiente is None:
        trpr.append(nuevo)
    else:
        siguiente.addprevious(nuevo)
    return True


def _atar_titulo(tc) -> int:
    """Pone `w:keepNext` en los párrafos de la celda que preceden a una tabla."""
    atados = 0
    hijos = list(tc)
    for i, h in enumerate(hijos):
        if h.tag != qn("w:p"):
            continue
        if not any(x.tag == qn("w:tbl") for x in hijos[i + 1:]):
            continue
        atados += _atar(h)
    return atados


#: Lo que puede traer la celda de una tabla externa para que se la saque.
HIJOS_DE_CONTENEDOR = {qn(f"w:{t}") for t in (
    "p", "tbl", "bookmarkStart", "bookmarkEnd")}


def _vacio(p) -> bool:
    """¿Es un párrafo sin nada que se imprima ni a lo que se pueda remitir?"""
    return p.tag == qn("w:p") and all(h.tag == qn("w:pPr") for h in p)


def _atar(p) -> bool:
    ppr = p.find(qn("w:pPr"))
    if ppr is None:
        ppr = p.makeelement(qn("w:pPr"), {})
        p.insert(0, ppr)
    if ppr.find(qn("w:keepNext")) is not None:
        return False
    ppr.append(ppr.makeelement(qn("w:keepNext"), {}))
    _ordenar_ppr(ppr)
    return True


def _desenvolver(tbl, cuenta: dict[str, int]) -> None:
    """Saca al cuerpo el contenido de la tabla externa de una celda.

    Solo se toca una tabla del cuerpo con una fila y una celda que contenga
    otra tabla y nada más que párrafos, tablas y marcadores: eso es lo que
    escribe Quarto para una tabla con `{#tbl-…}`. Las figuras también van en
    una tabla de una celda, pero sin otra tabla dentro, y se quedan como están.

    Los párrafos que salen de la celda pasan por el mismo arreglo que los de
    dentro de una tabla (un solo `w:pPr`), y los que van antes de la tabla
    quedan atados a ella. Los conteos se suman en `cuenta`.
    """
    padre = tbl.getparent()
    if padre is None or padre.tag != qn("w:body"):
        return
    filas = tbl.findall(qn("w:tr"))
    if len(filas) != 1:
        return
    celdas = filas[0].findall(qn("w:tc"))
    if len(celdas) != 1:
        return
    hijos = [h for h in celdas[0] if h.tag != qn("w:tcPr")]
    if not any(h.tag == qn("w:tbl") for h in hijos):
        return
    if any(h.tag not in HIJOS_DE_CONTENEDOR for h in hijos):
        return
    # La celda tiene que acabar en un párrafo, y Quarto le pone uno vacío. En
    # el cuerpo sobra: dejaría una línea en blanco entre la tabla y su nota.
    # Se conserva si lo que sigue es otra tabla, porque dos tablas seguidas
    # sin un párrafo en medio se funden en una.
    siguiente = tbl.getnext()
    if (hijos and _vacio(hijos[-1]) and siguiente is not None
            and siguiente.tag == qn("w:p")):
        hijos = hijos[:-1]
    for i, h in enumerate(hijos):
        if h.tag == qn("w:p"):
            cuenta["pPr_fundidos"] += _fundir_pprs(h)
            if any(x.tag == qn("w:tbl") for x in hijos[i + 1:]):
                cuenta["titulos_atados"] += _atar(h)
        tbl.addprevious(h)
    padre.remove(tbl)
    cuenta["tablas_desenvueltas"] += 1


def arreglar(ruta: pathlib.Path) -> dict[str, int]:
    """Aplica los arreglos sobre el .docx en su sitio. Devuelve los conteos."""
    doc = Document(str(ruta))
    cuerpo = doc.element.body
    cuenta = {"tablas_desenvueltas": 0, "pPr_fundidos": 0, "jc_duplicados": 0,
              "filas_sin_partir": 0, "titulos_atados": 0}
    for tbl in cuerpo.findall(qn("w:tbl")):
        _desenvolver(tbl, cuenta)
    for tbl in cuerpo.iter(qn("w:tbl")):
        for p in tbl.iter(qn("w:p")):
            if _fundir_pprs(p):
                cuenta["pPr_fundidos"] += 1
            ppr = p.find(qn("w:pPr"))
            if ppr is not None and _una_alineacion(ppr):
                cuenta["jc_duplicados"] += 1
        anidada = any(t is not tbl for t in tbl.iter(qn("w:tbl")))
        for tr in tbl.findall(qn("w:tr")):
            if anidada:
                for tc in tr.findall(qn("w:tc")):
                    cuenta["titulos_atados"] += _atar_titulo(tc)
            elif _no_partir(tr):
                cuenta["filas_sin_partir"] += 1
    doc.save(str(ruta))
    return cuenta


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("docx", type=pathlib.Path)
    a = ap.parse_args(argv)
    if not a.docx.exists():
        print(f"no existe: {a.docx}", file=sys.stderr)
        return 1
    cuenta = arreglar(a.docx)
    print(", ".join(f"{k}: {v}" for k, v in cuenta.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
