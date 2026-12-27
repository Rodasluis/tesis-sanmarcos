--[[
Anchos de columna según el contenido de la tabla.

Pandoc reparte el ancho de una tabla de Markdown según los guiones de la línea
que separa el encabezado del cuerpo. Las tablas que el código escribe con
`DataFrame.to_markdown()` ponen tantos guiones como caracteres tiene la celda más
ancha, así que una columna de cifras cortas («0.005») junto a una de texto largo
se queda con un 6 % del ancho y la cifra se parte en varias líneas. En Word se
ve mal, y en el PDF que exige Cybertesis también.

Este filtro vuelve a calcular los anchos, en puntos tipográficos:

1. Cada columna recibe al menos lo que ocupa su palabra o cifra más larga, que
   no se puede partir, más el margen interior de la celda.
2. Si sobra espacio, se lo llevan las columnas de texto que lo necesitan para
   no partirse en más líneas, sin pasar del ancho del texto.
3. Si no alcanza, las columnas cuya palabra más larga cabe conservan su
   ancho, y el resto del espacio se reparte por igual entre las que tienen las
   palabras más largas. Esas palabras se partirán de todos modos; así no se
   parten también las que cabían (una huella, una cifra).

Las medidas de la página llegan en el metadato `anchos-de-tabla`, que
`entregar.py` lee de la plantilla de referencia del perfil:

    anchos-de-tabla:
      ancho-texto: 439.4   # ancho del texto, en puntos
      letra: 12            # tamaño de la letra de las celdas, en puntos
      letra-codigo: 11     # tamaño de la letra del código en línea, en puntos
      relleno: 10.8        # margen interior izquierdo + derecho de la celda

El ancho de cada carácter es una aproximación por grupos a una letra con
remates del tipo Times; el encabezado, que va en negrita, se cuenta un 8 % más
ancho. El código en línea (nombres de archivo, huellas) va en una letra
monoespaciada, en la que cada carácter ocupa algo más de media letra. No es la
métrica exacta de ninguna fuente: el filtro solo necesita que no se quede corto
en las palabras y cifras de una tabla.

El encabezado se cuenta como si ocupara dos líneas: un título de columna largo
puede partirse entre palabras, y si se contara entero le quitaría el espacio a
las columnas de texto del cuerpo.

Quarto pone el título de la tabla en una tabla externa de una celda, que tiene
su propio margen interior. Por eso el ancho disponible es el del texto menos
ese margen. Después del render, `herramientas/docx_tablas.py` saca la tabla de
ese contenedor; el filtro corre antes y no lo sabe, así que las columnas quedan
con una holgura de ese margen, que no se nota porque la tabla ocupa el ancho
entero.

Las tablas de una sola columna (las que Quarto usa para poner el título junto a
la tabla) no se tocan.
]]

local medidas = { ancho_texto = 439.4, letra = 12, letra_codigo = 11, relleno = 10.8 }

--- Holgura por columna, en puntos, para los redondeos.
local HOLGURA = 2
--- Cuánto más ancha es la negrita del encabezado que la letra normal.
local NEGRITA = 1.08
--- Ancho de un carácter de la letra monoespaciada, en fracciones de su tamaño.
local MONOESPACIADA = 0.56
--- En cuántas líneas puede partirse un encabezado sin que se vea mal.
local LINEAS_DE_ENCABEZADO = 2

--- Ancho de cada carácter, en fracciones del tamaño de la letra.
local ANCHO = {}
local ANCHO_POR_DEFECTO = 0.6

local function asignar(caracteres, ancho)
  for _, codigo in utf8.codes(caracteres) do
    ANCHO[codigo] = ancho
  end
end

asignar("0123456789₀₁₂₃₄₅₆₇₈₉", 0.5)
asignar(" .,:;'!|", 0.25)
asignar("ijltí", 0.28)
asignar("frs", 0.39)
asignar("acezáé", 0.45)
asignar("bdghknopquvxyóúüñ", 0.5)
asignar("mw", 0.78)
asignar("IÍ", 0.34)
asignar("J", 0.39)
asignar("FPS", 0.56)
asignar("ELTZ", 0.61)
asignar("BR", 0.67)
asignar("ACDGHKNOQUVXYÁÓÚÑ", 0.72)
asignar("MW", 0.95)
asignar("()[]{}-/\"", 0.34)
asignar("%&", 0.83)
asignar("—", 1.0)
asignar("+=<>×±−", 0.57)
asignar("«»–β", 0.5)
asignar("°", 0.4)

local function ancho_en_puntos(texto, factor)
  local em = 0
  for _, codigo in utf8.codes(texto) do
    em = em + (ANCHO[codigo] or ANCHO_POR_DEFECTO)
  end
  return em * medidas.letra * factor
end

local function ancho_de_codigo(texto)
  return (utf8.len(texto) or #texto) * MONOESPACIADA * medidas.letra_codigo
end

--- Las palabras de una celda con su ancho, y el ancho de la celda en una línea.
local function medir_celda(contenido, factor)
  local palabras, actual = {}, 0
  local function cerrar()
    if actual > 0 then
      table.insert(palabras, actual)
    end
    actual = 0
  end
  local function recorrer(elementos)
    for _, el in ipairs(elementos) do
      if el.t == "Str" then
        actual = actual + ancho_en_puntos(el.text, factor)
      elseif el.t == "Code" then
        local primera = true
        for parte in el.text:gmatch("%S+") do
          if not primera then
            cerrar()
          end
          actual = actual + ancho_de_codigo(parte)
          primera = false
        end
      elseif el.t == "Space" or el.t == "SoftBreak" or el.t == "LineBreak" then
        cerrar()
      elseif el.t == "Note" then
        actual = actual + medidas.letra * 0.5
      elseif el.t == "Math" or el.t == "RawInline" then
        actual = actual + ancho_en_puntos(el.text, factor)
      elseif el.content ~= nil then
        recorrer(el.content)
      else
        actual = actual + ancho_en_puntos(pandoc.utils.stringify(el), factor)
      end
    end
  end
  for _, bloque in ipairs(contenido) do
    if bloque.content ~= nil then
      recorrer(bloque.content)
    else
      actual = actual + ancho_en_puntos(pandoc.utils.stringify(bloque), factor)
    end
    cerrar()
  end
  local mayor, total = 0, 0
  for _, ancho in ipairs(palabras) do
    mayor = math.max(mayor, ancho)
    total = total + ancho
  end
  if #palabras > 1 then
    total = total + (#palabras - 1) * ancho_en_puntos(" ", factor)
  end
  return mayor, total
end

--- Para cada columna, lo que ocupa su palabra más larga y su celda más larga.
local function medir_fila(fila, factor, palabra, celda, lineas)
  for j, c in ipairs(fila.cells) do
    local mayor, total = medir_celda(c.contents, factor)
    palabra[j] = math.max(palabra[j] or 0, mayor)
    celda[j] = math.max(celda[j] or 0, mayor, total / lineas)
  end
end

local function medir_columnas(tabla)
  local palabra, celda = {}, {}
  for _, fila in ipairs(tabla.head.rows) do
    medir_fila(fila, NEGRITA, palabra, celda, LINEAS_DE_ENCABEZADO)
  end
  for _, cuerpo in ipairs(tabla.bodies) do
    for _, fila in ipairs(cuerpo.head) do
      medir_fila(fila, NEGRITA, palabra, celda, LINEAS_DE_ENCABEZADO)
    end
    for _, fila in ipairs(cuerpo.body) do
      medir_fila(fila, 1, palabra, celda, 1)
    end
  end
  for _, fila in ipairs(tabla.foot.rows) do
    medir_fila(fila, 1, palabra, celda, 1)
  end
  return palabra, celda
end

local function numero(valor)
  if valor == nil then
    return nil
  end
  return tonumber(pandoc.utils.stringify(valor))
end

local function leer_medidas(meta)
  local conf = meta["anchos-de-tabla"]
  if type(conf) ~= "table" then
    return nil
  end
  medidas.ancho_texto = numero(conf["ancho-texto"]) or medidas.ancho_texto
  medidas.letra = numero(conf["letra"]) or medidas.letra
  medidas.letra_codigo = numero(conf["letra-codigo"]) or medidas.letra
  medidas.relleno = numero(conf["relleno"]) or medidas.relleno
  return nil
end

local function recalcular(tabla)
  local n = #tabla.colspecs
  if n < 2 then
    return nil
  end
  local ancho = medidas.ancho_texto - medidas.relleno
  local palabra, celda = medir_columnas(tabla)
  local minimo, deseado = {}, {}
  local suma_minimo = 0
  for j = 1, n do
    minimo[j] = (palabra[j] or 0) + medidas.relleno + HOLGURA
    deseado[j] = math.max((celda[j] or 0) + medidas.relleno + HOLGURA, minimo[j])
    suma_minimo = suma_minimo + minimo[j]
  end

  local anchos = {}
  if suma_minimo >= ancho then
    -- Tope común para las columnas más anchas: con los mínimos en orden
    -- creciente, la primera que no cabe en su parte del espacio que queda
    -- fija el tope, y ella y todas las siguientes se quedan con él.
    local orden = {}
    for j = 1, n do
      orden[j] = minimo[j]
    end
    table.sort(orden)
    local tope, acumulado = ancho / n, 0
    for i, m in ipairs(orden) do
      local parte = (ancho - acumulado) / (n - i + 1)
      if m >= parte then
        tope = parte
        break
      end
      acumulado = acumulado + m
    end
    for j = 1, n do
      anchos[j] = math.min(minimo[j], tope) / ancho
    end
  else
    local sobra = ancho - suma_minimo
    local falta_total = 0
    for j = 1, n do
      falta_total = falta_total + (deseado[j] - minimo[j])
    end
    for j = 1, n do
      local extra = 0
      if falta_total > 0 then
        extra = math.min(deseado[j] - minimo[j],
                         sobra * (deseado[j] - minimo[j]) / falta_total)
      end
      anchos[j] = (minimo[j] + extra) / ancho
    end
  end

  for j = 1, n do
    tabla.colspecs[j] = { tabla.colspecs[j][1], anchos[j] }
  end
  return tabla
end

-- Dos pasadas: los metadatos se leen antes de tocar ninguna tabla.
return {
  { Meta = leer_medidas },
  { Table = recalcular },
}
