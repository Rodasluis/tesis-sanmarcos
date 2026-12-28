---
name: entregar
description: Genera los dos .docx con la nomenclatura exacta del art. 13, las declaraciones y el checklist del expediente. Es la etapa 9 del flujo.
disable-model-invocation: true
---

# /entregar — etapa 9

Convierte la tesis en los archivos que la facultad acepta, con los nombres y las
carpetas que exige la norma.

## Lo que la norma pide, literalmente

La Directiva de originalidad (RR N.° 000947-2026-R), art. 13 apartado A, pide
**dos archivos .docx** con nombres exactos, en dos carpetas:

```
entregables/
  TEXTO/
    Apellidos Nombres - Desarrollo Título - Año.docx      (+ .pdf)
    Apellidos Nombres - Protocolo y Complemento … .docx   (+ .pdf)
  DOCUMENTO/
    checklist_expediente.md
    declaracion_jurada_pids.md
    declaracion_de_originalidad.md
    declaracion_uso_de_ia.md        (solo si el tesista la pide)
    autorizacion_cybertesis.md
    metadata_complementaria.md
```

**Qué va en cada uno, y por qué importa.** El art. 13 A.2 reparte así:

| Archivo | Qué lleva |
|---|---|
| **Desarrollo** | El cuerpo de la investigación y nada más: «sin carátula, dedicatorias, agradecimientos, lista de figuras, lista de tablas, referencias bibliográficas ni anexos» |
| **Protocolo y Complemento** | La carátula, las dedicatorias, el agradecimiento, las listas de figuras y tablas, **la bibliografía** y los anexos |

El reparto no es cosmético: **el primero es el que se somete al análisis de
similitud**. La carátula y la bibliografía son texto que el tesista no redactó y
que coincide con el de cualquier otra tesis, así que dejarlas dentro infla el
porcentaje sin motivo. Por eso salen de ahí.

Lo hace `entregar.py` solo: pone la carátula en el segundo archivo e imprime
allí la bibliografía, aunque las citas estén en el primero.

**Los dos formatos hacen falta, y por normas distintas.** El .docx es lo que
exige el art. 13 para la evaluación de originalidad. El **PDF** es lo que exige
la directiva de depósito en Cybertesis (RR N.° 06893-R-18): «el documento estará
contenido íntegramente en un archivo PDF, el cual debe ser editable, sin claves».
El PDF se obtiene convirtiendo el .docx, no maquetándolo aparte, para que sean el
mismo documento.

Tres cosas que se olvidan y devuelven el expediente:

- **El entregable es .docx.** El PDF no sirve, aunque se vea mejor.
- **Las tablas y las fórmulas van como texto**, no como imágenes. Una tabla
  pegada como captura es, además, la falta del art. 30 c).
- **Los nombres son los de arriba**, con los apellidos del bachiller y el título
  tal como aparece en la carátula.

## 1. Marca la etapa y comprueba antes de generar

```
uv run python -c "from herramientas import registro_ia; registro_ia.marcar_etapa('entregar')"
uv run python -m herramientas.entregar --comprobar
```

`--comprobar` revisa sin escribir nada: que estén los datos de entrega, que el
.docx no tenga tablas como imagen, que la numeración de páginas esté bien.
Córrelo primero, siempre.

Si faltan los datos del tesista, se completan en
`entregables/datos_de_entrega.yaml`. Los nombres de archivo salen de ahí tal
cual, así que se escriben como deben aparecer: con tildes, con los dos
apellidos, con el título completo.

## 2. Genera

```
uv run python -m herramientas.entregar
```

Hace cuatro cosas: reparte los capítulos entre los dos .docx, los renderiza con
la plantilla del perfil activo, arregla la numeración —romanos en preliminares,
árabigos desde la introducción, que es lo que pide el Anexo 2A— y escribe las
declaraciones y el checklist.

## 3. Mira los .docx de verdad

Ábrelos. El render puede salir sin error y quedar mal, y esto es lo último que
pasa antes de que lo lea un jurado. Comprueba:

- La carátula: la pone la herramienta, con el escudo de la UNMSM y el orden de
  las tesis publicadas en Cybertesis. Comprueba que los **datos** sean los tuyos
  —facultad, escuela, título profesional, nombre del asesor— porque salen de
  `entregables/datos_de_entrega.yaml` y eso lo llenas tú.
- El PDF existe junto a cada .docx y se ve igual que él.
- La numeración cambia de romanos a árabigos **en la introducción**, no antes ni
  después.
- El resumen y el abstract no pasan de 200 palabras, y hay 5 palabras clave y 5
  keywords.
- Las tablas son tablas. Las fórmulas son texto.
- La bibliografía trae solo lo citado en el texto, que es lo que dice el Anexo 2B.

## 4. Las dos declaraciones no son lo mismo

**La declaración jurada del Anexo 4 sí es un requisito.** Es la autorización para
evaluar la tesis en PIDS, y va en el expediente.

**La declaración de uso de IA no la exige ninguna norma leída** (está en
`normativa/requisitos.md`, P-01), y por eso **no se genera salvo que el tesista
la pida**:

```
uv run python -m herramientas.entregar --declaracion-ia
```

o `declaracion_uso_de_ia: true` en `entregables/datos_de_entrega.yaml`. No la
ofrezcas ni la generes por tu cuenta: presentarla es decisión suya (CLAUDE.md,
principio 5). Si la pide, se arma desde `registro/registro_ia.jsonl` y describe
con exactitud en qué ayudó Claude. Sin pedirla, `entregar` quita la que haya
quedado de una generación anterior.

## 5. El checklist del expediente

`DOCUMENTO/checklist_expediente.md` lista los trámites de la facultad del perfil
activo. Es **información**, no una puerta: el tesista llegó hasta aquí sin que
nadie le pidiera un papel y así se queda.

Lo que sí hay que avisarle, porque tiene fecha:

- **El certificado de similitud vence a los 90 días** (art. 19). Si se vence, hay
  que repetir el trámite.
- **Desde la segunda revisión, PIDS cuesta S/ 20.** Vale la pena que la primera
  salga bien.
- El umbral es **0 % a 20 %**, medido en PIDS. Nada de lo que corre en este
  repositorio mide ese número.

Si el perfil no está `verificado`, dilo aquí: los requisitos pueden diferir y el
checklist es lo mejor que tenemos, no la verdad oficial. La fuente de verdad es
la secretaría de su facultad.

## 6. Punto de decisión

Decisión: **conformidad con lo que se va a entregar**.

- Enséñale las rutas de los dos .docx y las declaraciones.
- Dile explícitamente qué va a firmar y qué no es obligatorio.
- Preguntas de comprensión: en qué formato se entrega y por qué no PDF; qué pasa
  si el certificado de similitud vence.

Registra con etapa `entregar`.

## Qué NO hacer aquí

- Generar la declaración de uso de IA, o mencionar la IA en los entregables, sin
  que el tesista lo pida; o presentarla como un requisito.
- Convertir una tabla o una fórmula en imagen para que "entre mejor". Es la falta
  del art. 30 c).
- Inventar un requisito de la facultad que no esté en `normativa/requisitos.md`.
- Decir que la tesis "pasa" el umbral de similitud. No lo sabemos.
- Firmar o declarar nada por el tesista.
