"""Busca en los documentos de la tesis menciones de la IA y del proceso de trabajo.

Principio 5 de CLAUDE.md: los documentos de la tesis no mencionan la IA —ni a
Claude, ni agentes, ni críticos, ni el jurado simulado, ni revisiones
automatizadas— salvo que el tesista lo pida. Tampoco llevan las notas del flujo de
trabajo del repositorio que delatan quién hizo qué: «aprobado por el tesista», «a
pedido del tesista», «la respuesta textual del tesista», «la decisión de la etapa
5» o la ruta de un registro de `decisiones/`. Las tesis aprobadas de la UNMSM no
traen nada de eso, y para nombrar un paso del trabajo se describe lo que se hizo,
no quién lo hizo.

Qué revisa:

1. Los `.qmd` y `.md` de `proyecto/`, `capitulos/` y `sustentacion/`, fuera de los
   bloques de código: el código que quita una mención para reproducir un texto no
   es una mención.
2. El texto de los `.docx` de `entregables/TEXTO/` y `entregables/PROYECTO/`, que
   incluye lo que los capítulos imprimen desde `resultados/`, como el plan de
   análisis que reproducen los anexos.

Lo propio del repositorio (sus críticos, su jurado simulado, sus notas de flujo y
sus comandos) es error; la IA en general es aviso, porque puede ser el tema de la
tesis o el de una obra citada. Si el tesista pidió mencionar la IA en sus
documentos (`mencionar_ia: true` en `entregables/datos_de_entrega.yaml`), todo
queda como información.

Uso:
    uv run python -m herramientas.verificar_menciones_ia
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

import yaml

from herramientas.informe import Informe

RAIZ = pathlib.Path(__file__).resolve().parent.parent

CARPETAS_TEXTO = ("proyecto", "capitulos", "sustentacion")
CARPETAS_DOCX = (pathlib.Path("entregables") / "TEXTO", pathlib.Path("entregables") / "PROYECTO")

#: Qué se busca, con qué gravedad y por qué. Los patrones son estrechos a propósito:
#: «valor crítico», «agente económico» o «el jurado» de la sustentación son castellano
#: normal. Lo propio del repositorio —sus críticos, su jurado simulado, sus notas de
#: flujo, sus comandos— nunca tiene lugar en la tesis y es error. La IA en general
#: puede ser el tema de una tesis o el de una obra citada, así que es aviso.
MENCIONES: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    ("error", "nombra un crítico del repositorio", re.compile(
        r"\bcr[ií]tic[oa]s?[ -](?:de[ -])?(?:c[oó]digo|redacci[oó]n|datos|citas|"
        r"identificaci[oó]n|perfil|codificaci[oó]n)\b", re.I)),
    ("error", "nombra el jurado simulado", re.compile(
        r"\bjurados? simulados?\b|\betapa de(?:l)? jurado\b|"
        r"\bjurado-(?:metodol[oó]gico|tem[aá]tico|formal)\b", re.I)),
    ("error", "menciona un agente o una revisión automatizada", re.compile(
        r"\bsubagentes?\b|\bagentes? de (?:IA|inteligencia artificial)\b|"
        r"\brevisi[oó]n(?:es)? automatizadas?\b|\brondas? de(?:l)? (?:revisi[oó]n|cr[ií]tic)",
        re.I)),
    ("error", "deja una nota del flujo de trabajo", re.compile(
        r"\baprobad[oa]s? por el (?:o la )?tesista\b|\ba pedido del (?:o la )?tesista\b|"
        r"\brespuesta textual\b|\bdecisi[oó]n de la etapa\b|\bregistro_ia\b|\bdecisiones/", re.I)),
    ("error", "nombra un comando del repositorio", re.compile(
        r"(?<![\w/.])/(?:jurado|redactar|afinar-idea|explorar-datos|analizar|"
        r"sustentacion|verificar|entregar|autopiloto|checkpoint)\b")),
    ("aviso", "menciona la IA", re.compile(
        r"\b(?:Claude|Anthropic|ChatGPT|LLM|IA)\b|"
        r"\b(?:[Ii]nteligencia artificial|[Mm]odelos? de lenguaje)\b")),
)

BLOQUE_CODIGO = re.compile(r"^\s*(```|~~~)")


def _pidio_mencionar(raiz: pathlib.Path) -> bool:
    ruta = raiz / "entregables" / "datos_de_entrega.yaml"
    if not ruta.exists():
        return False
    try:
        datos = yaml.safe_load(ruta.read_text(encoding="utf8")) or {}
    except yaml.YAMLError:
        return False
    return isinstance(datos, dict) and datos.get("mencionar_ia") is True


def _lineas_de_texto(ruta: pathlib.Path) -> list[tuple[int, str]]:
    """Líneas de un .qmd o .md fuera de los bloques de código, con su número."""
    salida, en_codigo = [], False
    for n, linea in enumerate(ruta.read_text(encoding="utf8", errors="replace").splitlines(), 1):
        if BLOQUE_CODIGO.match(linea):
            en_codigo = not en_codigo
            continue
        if not en_codigo:
            salida.append((n, linea))
    return salida


def _lineas_de_docx(ruta: pathlib.Path) -> list[tuple[int | None, str]]:
    """Párrafos de un .docx, también los de las tablas."""
    from docx import Document

    doc = Document(str(ruta))
    parrafos = [p.text for p in doc.paragraphs]
    for tabla in doc.tables:
        for fila in tabla.rows:
            parrafos.extend(celda.text for celda in fila.cells)
    return [(None, p) for p in parrafos if p.strip()]


def archivos(raiz: pathlib.Path) -> list[pathlib.Path]:
    salida: list[pathlib.Path] = []
    for sub in CARPETAS_TEXTO:
        d = raiz / sub
        if d.exists():
            salida.extend(sorted(p for p in d.rglob("*") if p.suffix in {".qmd", ".md"}))
    for sub in CARPETAS_DOCX:
        d = raiz / sub
        if d.exists():
            salida.extend(sorted(p for p in d.glob("*.docx") if not p.name.startswith("~$")))
    return salida


def verificar(raiz: pathlib.Path = RAIZ) -> Informe:
    inf = Informe("verificar_menciones_ia", "Menciones de la IA en los documentos", raiz=raiz)
    pidio = _pidio_mencionar(raiz)
    revisados = archivos(raiz)
    inf.anotar(archivos_revisados=len(revisados), mencionar_ia_pedido=pidio)
    for ruta in revisados:
        lineas = _lineas_de_docx(ruta) if ruta.suffix == ".docx" else _lineas_de_texto(ruta)
        vistos: set[tuple[str, str]] = set()  # en un .docx no hay líneas: una vez por texto
        for n, texto in lineas:
            for nivel, motivo, patron in MENCIONES:
                m = patron.search(texto)
                if not m:
                    continue
                clave = (motivo, m.group(0).lower())
                if n is None and clave in vistos:
                    continue
                vistos.add(clave)
                if nivel == "error":
                    mensaje = (f"{motivo}: «{m.group(0)}». Los documentos de la tesis no "
                               f"mencionan la IA ni el proceso de trabajo salvo que el "
                               f"tesista lo pida (CLAUDE.md, principio 5): se describe lo "
                               f"que se hizo, no quién lo hizo")
                else:
                    mensaje = (f"{motivo}: «{m.group(0)}». Si no es el tema de la tesis ni "
                               f"el título de una obra citada, quítalo: los documentos no "
                               f"mencionan la IA salvo que el tesista lo pida (CLAUDE.md, "
                               f"principio 5)")
                if pidio:
                    inf.info("M03", mensaje, archivo=ruta, linea=n)
                elif nivel == "error":
                    inf.error("M01", mensaje, archivo=ruta, linea=n)
                else:
                    inf.aviso("M02", mensaje, archivo=ruta, linea=n)
    return inf


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raiz", type=pathlib.Path, default=RAIZ)
    ap.add_argument("--sin-informe", action="store_true")
    ap.add_argument("--detalle", action="store_true")
    args = ap.parse_args(argv)
    inf = verificar(args.raiz)
    print(inf.volcar(en_disco=not args.sin_informe, mostrar_info=args.detalle))
    return inf.codigo_salida()


if __name__ == "__main__":
    sys.exit(main())
