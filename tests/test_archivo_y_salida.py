import datetime as dt

from plazo import boe, salida
from plazo.archivo import Archivo, situacion, vigente

HOY = dt.date(2026, 12, 20)


def convocatoria(**mas):
    return {
        "id": "BOE-A-2026-1", "fecha": "2026-12-01", "titulo": "t", "ambito": "local",
        "organismo": "Ayuntamiento de Prueba", "provincia": "Cáceres",
        "puestos": [{"n": 2, "puesto": "Conserje; portería", "acceso": ["libre"], "grupo": "E"}],
        "plazo": {"texto": "20 días hábiles", "seguro": True, "cierre": "2026-12-31"},
    } | mas  # fmt: skip


def test_guardar_y_volver_a_leer(tmp_path):
    a = Archivo(tmp_path)
    assert a.anotar(convocatoria()) is True
    assert a.anotar(convocatoria()) is False
    a.estado["ultimo"] = "2026-12-01"
    a.guardar()
    antes = (tmp_path / "convocatorias-2026.jsonl").read_bytes()
    b = Archivo(tmp_path)
    b.guardar()
    assert (tmp_path / "convocatorias-2026.jsonl").read_bytes() == antes


def test_los_cambios_se_suman_y_sobreviven_a_una_relectura(tmp_path):
    a = Archivo(tmp_path)
    a.anotar(convocatoria())
    nuevo = {
        "id": "BOE-A-2026-9", "fecha": "2026-12-20", "cambia": ["BOE-A-2026-1"],
        "organismo": "Ayuntamiento de Prueba", "que": "abre plazo",
        "plazo": {"texto": "10 días hábiles", "seguro": True, "cierre": "2027-01-05"},
    }  # fmt: skip
    a.aplicar(nuevo)
    a.aplicar(nuevo)
    a.anotar(convocatoria())
    c = a.convocatorias["BOE-A-2026-1"]
    assert len(c["cambios"]) == 1
    assert situacion(c, HOY)["cierre"] == "2027-01-05"


def test_un_enlace_equivocado_no_toca_a_otro_ayuntamiento(tmp_path):
    a = Archivo(tmp_path)
    a.anotar(convocatoria())
    a.anotar(convocatoria(id="BOE-A-2026-2", organismo="Ayuntamiento de Otro"))
    cambio = {"id": "x", "fecha": "2026-12-20", "organismo": "Ayuntamiento de Otro", "que": "retira",
              "cambia": ["BOE-A-2026-1", "BOE-A-2026-2"]}  # fmt: skip
    assert a.aplicar(cambio) == ["BOE-A-2026-2"]
    assert not situacion(a.convocatorias["BOE-A-2026-1"], HOY)["retirada"]


def test_solo_salen_las_abiertas(tmp_path):
    a = Archivo(tmp_path)
    a.anotar(convocatoria())
    assert len(salida.filas(a, dt.date(2026, 12, 31))) == 1
    assert salida.filas(a, dt.date(2027, 1, 1)) == []


def test_calendario_valido(tmp_path):
    a = Archivo(tmp_path)
    a.anotar(convocatoria())
    f = salida.filas(a, dt.date(2026, 12, 2))[0]
    texto = salida.calendario("Prueba", [(f, f["q"])], "20261202T080000Z")
    assert all(len(linea.encode()) <= 75 for linea in texto.split("\r\n"))
    junto = texto.replace("\r\n ", "")
    assert "DTSTART;VALUE=DATE:20261231" in junto
    assert "DTEND;VALUE=DATE:20270101" in junto
    assert "Conserje\\; portería" in junto


def test_ampliado_solo_para_algunas_plazas():
    dos = [{"n": 1, "puesto": p, "acceso": ["libre"]} for p in ("Auxiliar", "Coordinador")]
    cambio = {"id": "x", "fecha": "2026-12-20", "que": "abre plazo", "parcial": True,
              "plazo": {"seguro": True, "cierre": "2027-01-26"}}  # fmt: skip
    c = convocatoria(puestos=dos, cambios=[cambio])
    # Mientras siga abierto el primer plazo vale ese, para que nadie llegue tarde.
    s = situacion(c, dt.date(2026, 12, 31))
    assert (s["cierre"], s["seguro"]) == ("2026-12-31", False)
    s = situacion(c, dt.date(2027, 1, 1))
    assert (s["cierre"], s["motivo"]) == ("2027-01-26", "reabierto solo para algunas")
    assert situacion(convocatoria(cambios=[cambio]), HOY)["cierre"] == "2027-01-26"


def test_una_correccion_cambia_lo_que_se_publica():
    c = convocatoria(cambios=[{"id": "x", "fecha": "2026-12-20", "que": "corrige",
                               "corregido": {"organismo": "Ayuntamiento de Verdad"}}])  # fmt: skip
    assert vigente(c)["organismo"] == "Ayuntamiento de Verdad"
    assert c["organismo"] == "Ayuntamiento de Prueba"


def test_el_sumario_con_un_nivel_de_mas():
    item = {"identificador": "BOE-A-2026-1", "titulo": "x"}
    otro = {"identificador": "BOE-A-2026-2", "titulo": "y"}
    epigrafe = {"nombre": "Personal funcionario y laboral", "item": [item, otro]}
    normal = {"codigo": "2B", "departamento": {"nombre": "ADMINISTRACIÓN LOCAL", "epigrafe": epigrafe}}
    raro = {"codigo": "2B", "departamento": [{"nombre": "ADMINISTRACIÓN LOCAL", "texto": {"epigrafe": [epigrafe]}}]}
    for seccion in (normal, raro):
        hallados = boe.oposiciones({"diario": [{"seccion": [seccion, {"codigo": "3", "item": item}]}]})
        assert hallados == [
            ("BOE-A-2026-1", "ADMINISTRACIÓN LOCAL", "Personal funcionario y laboral"),
            ("BOE-A-2026-2", "ADMINISTRACIÓN LOCAL", "Personal funcionario y laboral"),
        ]


def test_dias_de_mas_y_cambio_sin_fecha():
    mas = {"id": "BOE-A-2026-8", "fecha": "2026-12-21", "que": "abre plazo", "plazo": {"mas": [5, "naturales"]}}
    base = convocatoria()
    antes = dt.date.fromisoformat(situacion(base, HOY)["cierre"])
    despues = dt.date.fromisoformat(situacion(convocatoria(cambios=[mas]), HOY)["cierre"])
    assert 5 <= (despues - antes).days <= 8
    toca = {"id": "BOE-A-2026-9", "fecha": "2026-12-21", "que": "toca el plazo"}
    s = situacion(convocatoria(cambios=[toca]), antes + dt.timedelta(1))
    assert (s["cierre"], s["vista"], s["seguro"]) == (None, "2026-12-21", False)
