import json

import pytest

from plazo import salida, sedes
from plazo.como import como


def test_enlace_a_la_sede():
    p = ["3.1 La solicitud se presentará a través de la sede electrónica de la Universidad: https://sede.uma.es, "
         "en el trámite «Solicitud genérica»."]  # fmt: skip
    assert como(p) == {"enlace": "https://sede.uma.es"}


def test_la_pagina_del_impreso_no_es_donde_se_presenta():
    p = ["Las solicitudes se ajustarán al modelo que está disponible en la página www.ejemplo.es."]
    assert "enlace" not in como(p)


def test_lista_de_sitios_debajo():
    p = [
        "Las solicitudes, cumplimentadas e impresas, se presentarán:",
        "a) en el Registro General del propio Consejo,",
        "b) en los registros a que se refiere el artículo 16.4 de la Ley 39/2015, de 1 de octubre,",
        "c) en la sede electrónica https://registroelectronico.poderjudicial.es/tramites/TR1 con certificado.",
        "3. El plazo será de quince días hábiles.",
    ]
    assert como(p) == {"registro": True, "enlace": "https://registroelectronico.poderjudicial.es/tramites/TR1"}


def test_solo_por_internet_quita_el_registro():
    p = [
        "Las solicitudes se presentarán exclusivamente por medios electrónicos en https://sede.uva.es.",
        "También podrán presentarse solicitudes según el artículo 16.4 de la Ley 39/2015.",
    ]
    assert como(p) == {"enlace": "https://sede.uva.es", "electronica": True}


@pytest.mark.parametrize("texto", [
    "Los recursos contra la lista de admitidos se presentarán en https://sede.uva.es.",
    "Quienes no superen el examen no podrán participar en la bolsa.",
    "En el «Boletín Oficial de la Provincia de Jaén» número 3, de 2 de enero de 2026, se han publicado las bases.",
])  # fmt: skip
def test_lo_que_no_habla_de_apuntarse(texto):
    assert como([texto]) == {}


def test_sede_de_un_ayuntamiento_y_de_su_patronato():
    s = sedes.de("Ayuntamiento de Petrer", "Alicante")
    assert s["k"] == "sede" and "de" not in s
    p = sedes.de("Ayuntamiento de Valls, Patronato Municipal de Deportes", "Tarragona")
    assert p["de"] == "Ayuntamiento de Valls"
    g = sedes.de("Gerencia Municipal de Urbanismo del Ayuntamiento de Los Realejos", "Santa Cruz de Tenerife")
    assert g["de"] == "Ayuntamiento de Los Realejos"


def test_no_confunde_pueblos_del_mismo_nombre():
    """El Campillo está en Huelva y en Valladolid: sin la provincia no se elige."""
    huelva = sedes.de("Ayuntamiento de El Campillo", "Huelva")
    valladolid = sedes.de("Ayuntamiento de El Campillo", "Valladolid")
    assert huelva and huelva != valladolid
    assert sedes.de("Ayuntamiento de El Campillo", None) is None


@pytest.mark.parametrize("a,b,provincia", [
    ("Ayuntamiento de La Vall d'Uixó", "Ayuntamiento de Vall d'Uixó, la", "Castellón"),
    ("Ayuntamiento de Alcoy/Alcoi", "Ayuntamiento de Alcoi", "Alicante"),
    ("Ayuntamiento del Prat de Llobregat", "Ayuntamiento de El Prat de Llobregat", "Barcelona"),
])  # fmt: skip
def test_nombres_escritos_de_varias_maneras(a, b, provincia):
    assert sedes.de(a, provincia) and sedes.de(a, provincia)["u"] == sedes.de(b, provincia)["u"]


def test_quien_no_esta_en_la_tabla_sale_sin_enlace():
    assert sedes.de("Mancomunidad que no existe", "Soria") is None


def test_la_tabla_de_sedes_esta_sana():
    datos = json.loads(sedes.FICHERO.read_text(encoding="utf-8"))
    for grupo in ("municipios", "entidades", "boletines"):
        for e in datos[grupo]:
            for clave in ("s", "w", "u"):
                assert e.get(clave, "https://x").startswith(("https://", "http://"))
                assert " " not in e.get(clave, "")
    assert sedes.boletin("Boletín Oficial de la Provincia de Jaén")


def test_portal_funciona_sale_sin_enlace():
    c = {"ambito": "estado", "organismo": "X", "como": {"funciona": True, "enlace": "https://www.funciona.es/a"}}
    assert salida.donde(c, {}) == {"h": {"fu": 1}}
