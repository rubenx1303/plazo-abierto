import datetime as dt

import pytest

from plazo import boe, pagina

PAGINA = """
<h1 class="fuera">Agencia Estatal</h1><ul><li>Menú</li></ul>
<h3 class="documento-tit">Resolución por la que se amplía el plazo.</h3>
<dl><dt>Publicado en:</dt>
<dd>«<abbr>BOE</abbr>» <abbr>núm.</abbr> 307, de 11 de diciembre de 2026, páginas 1 a 2</dd>
<dt>Departamento:</dt><dd>Universidades</dd><dt>Referencia:</dt><dd>BOE-A-2026-7</dd></dl>
<div id="textoxslt"><p class="parrafo">Uno &amp;
  <em>dos</em>.</p><h5 class="articulo">Primero.</h5><p>Tres.</p></div><!-- #textoxslt -->
<div id="analisis"><h4>ANÁLISIS</h4><ul><li>Rango: Resolución</li>
<li>Fecha de publicación: 11/12/2026</li><li>Turno libre: 15 plazas.</li></ul>
<h5>Referencias posteriores</h5><ul><li>SE CORRIGE (Ref. <a href="/buscar/doc.php?id=BOE-A-2026-9">x</a>)</li></ul>
<h5>Referencias anteriores</h5>
<ul><li>AMPLÍA el plazo de la Resolución (Ref. <a href="/buscar/doc.php?id=BOE-A-2026-3">x</a>).</li></ul></div>
<p class="linkSubir"><a href="#top">subir</a></p><ul><li>Contactar</li></ul>
"""


def test_leer():
    assert pagina.leer(PAGINA) == {
        "id": "BOE-A-2026-7",
        "departamento": "Universidades",
        "fecha": dt.date(2026, 12, 11),
        "titulo": "Resolución por la que se amplía el plazo.",
        "notas": ["Turno libre: 15 plazas."],
        "anteriores": [{"a": "BOE-A-2026-3", "que": "AMPLÍA"}],
        "parrafos": ["Uno & dos.", "Primero.", "Tres."],
    }


def test_si_la_pagina_cambia_se_nota():
    with pytest.raises(pagina.PaginaRara):
        pagina.leer("<html><h3>En mantenimiento</h3></html>")


def test_no_se_lee_lo_que_el_boe_pide_no_rastrear(monkeypatch):
    pedidos = []

    def pedir(url, guardar=None, **_):
        pedidos.append(url)
        return b"Disallow: /*BOE-A-2026-7$" if url == boe.ROBOTS else PAGINA.encode()

    monkeypatch.setattr(boe, "pedir", pedir)
    boe.excluidos.cache_clear()
    assert list(boe.anuncios(["BOE-A-2026-7", "BOE-A-2026-8"])) == ["BOE-A-2026-8"]
    boe.excluidos.cache_clear()
    assert not any("BOE-A-2026-7" in u for u in pedidos)
