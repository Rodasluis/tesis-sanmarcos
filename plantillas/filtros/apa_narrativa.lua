--[[
apa_narrativa.lua — «y» en las citas narrativas de APA, «&» en las demás.

APA 7 pide la conjunción en las citas narrativas («Porter y Zona (1993)
encuentran…») y el signo «&» dentro del paréntesis y en la lista de
referencias («(Porter & Zona, 1993)»). El estilo CSL no puede distinguir los
dos casos: pandoc no aplica el elemento <intext> de CSL 1.0.2, así que
`apa.csl` pone «&» en todas partes.

Este filtro corrige solo las citas narrativas. Para hacerlo necesita las citas
ya resueltas, y pandoc las resuelve (`--citeproc`) después de todos los
filtros Lua. Por eso el perfil declara `citeproc: false` y el filtro llama él
mismo a citeproc, con el mismo .bib, el mismo .csl y el mismo `nocite`, antes
de cambiar nada. Se ejecuta en `at: post-finalize`, el último punto de Quarto,
que es donde habría corrido `--citeproc`.

El filtro y `citeproc: false` van siempre juntos, y quien los escribe es
`activar_perfil.py` (en `_quarto.yml`) y `entregar.py` (en el encabezado del
documento combinado). Quarto no le pasa la clave `citeproc` al filtro, así que
este no puede comprobarla: si alguien lo declarara sin desactivar citeproc,
pandoc volvería a resolver las citas después y desharía el cambio, sin duplicar
la bibliografía.
]]

local function narrativa_con_y(cita)
  if cita.citations[1].mode ~= 'AuthorInText' then
    return nil
  end
  cita.content = cita.content:walk({
    Str = function(s)
      if s.text == '&' then
        return pandoc.Str('y')
      end
    end,
  })
  return cita
end

function Pandoc(doc)
  doc = pandoc.utils.citeproc(doc)
  return doc:walk({ Cite = narrativa_con_y })
end
