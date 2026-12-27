import datetime as dt

import pytest

from plazo import lectura

HOY = dt.date(2026, 12, 1)
BOE = "en el «Boletín Oficial del Estado»"


def anuncio(titulo, parrafos, departamento="ADMINISTRACIÓN LOCAL", nota="", fecha="2026-12-01", epigrafe=""):
    pagina = {
        "id": "BOE-A-2026-1",
        "fecha": dt.date.fromisoformat(fecha),
        "titulo": titulo,
        "parrafos": parrafos,
        "notas": [nota] if nota else [],
        "anteriores": [],
    }
    return lectura.leer(pagina, departamento, epigrafe)


LOCAL = (
    "Resolución de 20 de noviembre de 2026, del Ayuntamiento de Villanueva de la Serena (Badajoz), "
    "referente a la convocatoria para proveer varias plazas."
)


def test_ayuntamiento():
    a = anuncio(
        LOCAL,
        [
            "En el «Boletín Oficial de la Provincia de Badajoz» número 220, de 17 de noviembre de 2026, "
            "se han publicado íntegramente las bases que han de regir la convocatoria para proveer:",
            "Dos plazas de Administrativo/a, pertenecientes a la escala de Administración General, "
            "subescala Administrativa, por el sistema de concurso-oposición, en turno libre.",
            "Una plaza de Policía Local, por el sistema de oposición, en turno de movilidad.",
            "El plazo de presentación de solicitudes será de veinte días hábiles a contar desde el "
            f"siguiente al de la publicación de esta resolución {BOE}.",
        ],
    )
    assert a["provincia"] == "Badajoz"
    assert a["organismo"] == "Ayuntamiento de Villanueva de la Serena"
    assert a["plazo"] == {"texto": "20 días hábiles", "seguro": True, "cierre": "2026-12-31"}
    primera, segunda = a["puestos"]
    assert (primera["n"], primera["puesto"], primera["grupo"]) == (2, "Administrativo/a", "C1")
    assert primera["acceso"] == ["libre"]
    assert segunda["acceso"] == ["movilidad"]
    assert "grupo" not in segunda and "estudios" not in segunda


@pytest.mark.parametrize(
    "frase, cierre, motivo",
    [
        (f"El plazo de presentación de solicitudes será de quince días naturales, contados a partir del día siguiente al de la publicación de esta convocatoria {BOE}.", "2026-12-16", None),
        (f"3.1 Plazo: Quince (15) días hábiles contados a partir del día siguiente al de publicación de esta resolución {BOE}.", "2026-12-23", None),
        ("El plazo de presentación de solicitudes será del 4 de diciembre de 2026 al 18 de diciembre de 2026, ambos incluidos.", "2026-12-18", None),
        ("El plazo de presentación de solicitudes será de veinte días hábiles contados a partir del siguiente al de la publicación de esta convocatoria en el «Boletín Oficial de Navarra».", None, "cuenta desde otro boletín"),
        ("Contra esta resolución cabe recurso de reposición en el plazo de un mes desde su publicación.", None, "sin plazo"),
    ],
)  # fmt: skip
def test_plazo(frase, cierre, motivo):
    p = lectura.plazo([frase], HOY)
    assert p.get("cierre") == cierre
    assert p.get("motivo") == motivo


def test_agosto_se_avisa_fuera_de_los_ayuntamientos():
    titulo = "Resolución de 6 de julio de 2026, de la Subsecretaría, por la que se convoca proceso selectivo para ingreso, por el sistema general de acceso libre, en el Cuerpo de Prueba."
    frase = f"El plazo de presentación de solicitudes será de veinte días hábiles contados a partir del día siguiente al de la publicación de esta convocatoria {BOE}."
    a = anuncio(titulo, [frase], "MINISTERIO DE PRUEBA", "Convocatoria. 12 plazas", "2026-07-09")
    assert a["plazo"]["cierre"] == "2026-08-06"
    assert a["plazo"]["motivo"] == "agosto puede no contar"
    assert a["puestos"][0]["n"] == 12


def test_plazas_de_turno_libre_y_promocion_interna():
    titulo = "Resolución de 1 de diciembre de 2026, de la Subsecretaría, por la que se convoca proceso selectivo para ingreso, por el sistema general de acceso libre y promoción interna, en el Cuerpo de Prueba."
    a = anuncio(titulo, ["Nada."], "MINISTERIO DE PRUEBA", "Convocatoria. Turno libre 34 plazas. Promoción interna 50 plazas")
    assert [(p["n"], p["acceso"]) for p in a["puestos"]] == [(34, ["libre"]), (50, ["interna"])]


@pytest.mark.parametrize(
    "titulo, clase",
    [
        ("Resolución de la Universidad X, por la que se convocan pruebas selectivas.", "convocatoria"),
        ("Resolución de la Universidad X, por la que se publica convocatoria de proceso selectivo.", "convocatoria"),
        ("Orden por la que se aprueba la oferta de plazas y la convocatoria de pruebas selectivas 2026.", "convocatoria"),
        ("Resolución por la que se corrigen errores en la de 1 de junio, por la que se convoca proceso selectivo.", "cambio"),
        ("Resolución por la que, en ejecución de Auto, se abre nuevo plazo de presentación de solicitudes.", "cambio"),
        ("Resolución por la que se aprueba la relación de admitidos del proceso convocado por Orden de mayo.", None),
        ("Resolución por la que se declara desierta la convocatoria de libre designación.", None),
        (LOCAL, "convocatoria"),
    ],
)  # fmt: skip
def test_clase(titulo, clase):
    assert lectura.clase(titulo) == clase


def test_organismo_aunque_falte_el_articulo():
    titulo = "Resolución de 2 de noviembre de 2026, Ayuntamiento de Valls, Patronato Municipal de Deportes (Tarragona), referente a la convocatoria para proveer una plaza."
    a = anuncio(titulo, ["Una plaza de Conserje, en turno libre."])
    assert a["organismo"] == "Ayuntamiento de Valls, Patronato Municipal de Deportes"
    assert a["provincia"] == "Tarragona"


@pytest.mark.parametrize(
    "texto, n",
    [("una", 1), ("treinta y siete", 37), ("doscientas cincuenta", 250), ("1.704", 1704), ("veintidós", 22)],
)
def test_numero(texto, n):
    assert lectura.numero(texto) == n


@pytest.mark.parametrize(
    "puesto, estudios",
    [
        ("Trabajador/a Social", "uni"),
        ("Auxiliar Administrativo/a", "eso"),
        ("Administrativo/a", "bach"),
        ("Técnico/a de Administración General", "uni"),
        ("Escala de Gestión", "uni"),
        ("Asesor/a Jurídico/a del Centro de la Mujer", "uni"),
        ("Administrativo/a Intervención Tesorería", "bach"),
        ("Administrativo/a deportivo", None),
        ("Policía Local", None),
        ("Auxiliar de Enfermería", None),
        ("Administrativo/a de Tributos y Peón", None),
    ],
)
def test_estudios_por_profesion(puesto, estudios):
    assert lectura.estudios_por_profesion(puesto) == estudios


def test_el_resumen_se_suma_por_turnos():
    nota = "Convocatoria. Turno libre: 15 plazas. Promoción interna: 13 plazas. Promoción interna vertical 78 plazas."
    assert lectura.plazas_de_la_nota(nota) == {"libre": 15, "interna": 91}
    nota = "Turno libre 105 plazas. Turno de movilidad 28 plazas. Turno libre 1 plaza"
    assert lectura.plazas_de_la_nota(nota) == {"libre": 106, "movilidad": 28}


def test_la_coletilla_no_abre_una_plaza_interna():
    a = anuncio(LOCAL, ["Una plaza de Oficial de Obras, promoción interna, por el sistema de oposición, en turno libre."])
    assert a["puestos"][0]["acceso"] == ["interna"]


def test_un_arquitecto_tecnico_no_es_a1():
    a = anuncio(LOCAL, ["Una plaza de Arquitecto/a Técnico/a, perteneciente a la escala de Administración Especial, subescala Técnica y clase Superior, por el sistema de oposición, en turno libre."])
    assert "grupo" not in a["puestos"][0] and a["puestos"][0]["estudios"] == "uni"


ORIGINAL = {
    "id": "BOE-A-2026-1", "departamento": "Administración Local", "fecha": HOY, "notas": [], "anteriores": [],
    "titulo": "Resolución de 26 de noviembre de 2026, del Ayuntamiento de Zaragoza, referente a la convocatoria para proveer varias plazas.",
    "parrafos": [
        "Dos plazas de Auxiliar Administrativo/a, por el sistema de concurso, en turno libre.",
        "Una plaza de Peón, por el sistema de concurso, en turno libre.",
        "El plazo de presentación de solicitudes será de veinte días hábiles a contar desde el siguiente al de la publicación de esta resolución en el «Boletín Oficial del Estado».",
    ],
}  # fmt: skip


@pytest.mark.parametrize(
    "correccion, cambia",
    [
        ("En la página 3, donde dice: «Ayuntamiento de Zaragoza», debe decir: «Ayuntamiento de María de Huerva (Zaragoza)».",
         {"organismo": "Ayuntamiento de María de Huerva"}),
        ("Donde dice: «veinte dias hábiles», debe decir: «veinte dias naturales».",
         {"plazo": {"texto": "20 días naturales", "seguro": True, "cierre": "2026-12-21"}}),
        # «concurso» está en dos plazas: no se sabe cuál se corrige y no se toca ninguna.
        ("Donde dice: «concurso», debe decir: «oposición».", {}),
    ],
)  # fmt: skip
def test_donde_dice_debe_decir(correccion, cambia):
    pares = lectura.sustituciones(["Advertido error, se procede a su rectificación:", correccion])
    assert len(pares) == 1
    assert lectura.diferencias(ORIGINAL, pares, "ADMINISTRACIÓN LOCAL") == cambia


def test_donde_dice_en_parrafos_sueltos():
    assert lectura.sustituciones(["Donde dice:", "«once plazas».", "Debe decir:", "«doce plazas»."]) == [
        ("once plazas", "doce plazas")
    ]


def test_el_grupo_que_dice_el_boe_manda_sobre_el_deducido():
    leer = lectura.lineas_generales
    nota = "Convocatoria. Subgrupo C1. Turno libre: 5 plazas."
    assert leer("plazas de la Escala Administrativa", "Escala Administrativa", nota, [])[0]["grupo"] == "C1"
    sin = leer("plazas de la Escala Administrativa", "Escala Administrativa", "Turno libre: 5 plazas.", [])[0]
    assert (sin["estudios"], sin["deducido"], sin["n"]) == ("bach", True, 5)


def test_correccion_copiada_con_otra_puntuacion():
    malo = "Resolución de 26 de noviembre de 2026, del Ayuntamiento de Zaragoza referente a la convocatoria para proveer varias plazas"
    bueno = malo.replace("de Zaragoza", "de Utebo (Zaragoza)")
    assert lectura.diferencias(ORIGINAL, [(malo, bueno)], "ADMINISTRACIÓN LOCAL") == {"organismo": "Ayuntamiento de Utebo"}
    assert lectura.diferencias(ORIGINAL, [("20 dias hábiles", "15 días hábiles")], "ADMINISTRACIÓN LOCAL")["plazo"][
        "cierre"] == "2026-12-23"  # fmt: skip


def test_un_administrativo_en_la_escala_tecnica_queda_sin_estudios():
    a = anuncio(LOCAL, ["Una plaza de Administrativo/a, perteneciente a la escala de Administración Especial, subescala Técnica y clase Superior, por el sistema de oposición, en turno libre."])
    assert not {"grupo", "estudios"} & set(a["puestos"][0])


_AEAT = "Resolución de 3 de diciembre de 2026, de la Presidencia de la Agencia Estatal de Administración Tributaria, por la que "


@pytest.mark.parametrize(
    "titulo, nota, accesos",
    [
        (_AEAT + "se convocan procesos selectivos para ingreso, por el sistema general de acceso libre y promoción interna, en el Cuerpo de Prueba.",
         "Convocatoria. Turno libre 1065 plazas. Promoción interna 500 plazas", [["libre"], ["interna"]]),
        (_AEAT + "se convoca concurso para la provisión de puestos de trabajo.", "Convocatoria. 3 plazas", [["concurso"]]),
        ("Resolución de 1 de diciembre de 2026, de la Subsecretaría, por la que se convoca proceso selectivo para acceso a la Escala de Prueba, para el cambio de régimen jurídico del personal laboral fijo.",
         "Convocatoria. 9 plazas", [["concurso"]]),
        ("Resolución de 5 de noviembre de 2026, de la Dirección de Personal, por la que se publica la convocatoria del proceso de estabilización para turno de reserva por discapacidad en el Cuerpo de Prueba.",
         "Convocatoria. 222 plazas", [["discapacidad"]]),
    ],
)  # fmt: skip
def test_quien_puede_presentarse(titulo, nota, accesos):
    a = anuncio(titulo, ["Nada."], "MINISTERIO DE PRUEBA", nota)
    assert [p["acceso"] for p in a["puestos"]] == accesos


@pytest.mark.parametrize(
    "parrafos, texto, cierre",
    [
        # El plazo de otro trámite no tapa el de las solicitudes.
        ([f"Los interesados dispondrán de un plazo de quince días hábiles a partir del siguiente a la publicación de la convocatoria {BOE}.",
          "Las solicitudes se resolverán, y las pruebas no podrán comenzar antes de que transcurran dos días hábiles desde la fecha de publicación de la convocatoria de las pruebas."],
         "15 días hábiles", "2026-12-23"),
        (["Plazo de presentación: veinte días a contar desde el día siguiente de la publicación de esta convocatoria en el BOE.",
          "Todos los plazos señalados en esta convocatoria se entienden que son hábiles, excluyendo del cómputo los sábados y domingos."],
         "20 días hábiles", "2026-12-31"),
        ([f"El plazo de presentación de solicitudes será de quince días hábiles. Este plazo se iniciará el primer día hábil siguiente a la publicación de la presente resolución {BOE}."],
         "15 días hábiles", "2026-12-23"),
        ([f"Las solicitudes se presentarán en la sede, ctra. Colmenar Viejo, km 15, en el plazo de veinte días naturales contados a partir del siguiente al de la publicación del presente acuerdo {BOE}."],
         "20 días naturales", "2026-12-21"),
        ([f"Las solicitudes deben presentarse dentro del plazo máximo de quince días naturales, a contar desde el día siguiente de su publicación {BOE}."],
         "15 días naturales", "2026-12-16"),
    ],
)  # fmt: skip
def test_plazos_que_se_escapaban(parrafos, texto, cierre):
    p = lectura.plazo(parrafos, HOY)
    assert (p.get("texto"), p.get("cierre"), p["seguro"]) == (texto, cierre, True)


def test_fecha_entre_parentesis_del_otro_boletin():
    p = lectura.plazo(
        ["El plazo de solicitudes será de veinte días hábiles, contados a partir del día siguiente al de la publicación "
         "de la convocatoria en el «Boletín Oficial de la Comunidad de Madrid» (17 de noviembre de 2026)."], HOY,
    )  # fmt: skip
    assert (p["cierre"], p["seguro"]) == ("2026-12-16", False)


def test_turnos_que_solo_estan_en_el_resumen():
    titulo = "Resolución de 1 de octubre de 2026, de la Presidencia del Senado, por la que se convoca oposición para el Cuerpo de Letrados, por los turnos libre, restringido y de discapacidad."
    a = anuncio(titulo, ["Nada."], "CORTES GENERALES", "Convocatoria. Turno libre 3 plazas. Turno restringido 1 plaza. Turno discapacidad 1 plaza.")
    assert [(p["n"], p["acceso"][0]) for p in a["puestos"]] == [(3, "libre"), (1, "interna"), (1, "discapacidad")]


def test_plazas_solo_para_personas_con_discapacidad():
    titulo = "Resolución de 3 de julio de 2026, de la Secretaría de Estado, por la que se convoca proceso selectivo para ingreso, por el sistema general de acceso libre, como personal laboral fijo, en plazas reservadas para personas que acrediten discapacidad intelectual."
    a = anuncio(titulo, ["Nada."], "MINISTERIO DE PRUEBA", "Convocatoria. 301 plazas")
    assert [p["acceso"] for p in a["puestos"]] == [["discapacidad"]]


@pytest.mark.parametrize("puesto", ["Titulado/a Medio de Administración General", "Escala de Titulados de Escuelas Técnicas de Grado Medio", "Titulado/a Superior/a, especialidad Psicología"])
def test_titulado_pide_universidad(puesto):
    assert lectura.estudios_por_profesion(puesto) == "uni"


def test_otro_boletin_de_fecha():
    p = lectura.plazo(
        ["Que en el «Boletín Oficial del País Vasco» de fecha 23 de noviembre de 2026 se publicará la Orden que convoca el procedimiento.",
         "Que el plazo de presentación de solicitudes será de veinte días hábiles contados a partir del día siguiente al de la publicación "
         "de la convocatoria en el «Boletín Oficial del País Vasco»."], HOY,
    )  # fmt: skip
    assert (p["cierre"], p["seguro"]) == ("2026-12-22", False)


@pytest.mark.parametrize(
    "frase, que",
    [
        ("La presente corrección de errores no supone la apertura de un nuevo plazo ni amplía el plazo de presentación de solicitudes.", "corrige"),
        (f"Se abre un nuevo plazo de presentación de instancias de veinte días hábiles a partir del siguiente al de la publicación de la presente corrección {BOE}.", "abre plazo"),
    ],
)  # fmt: skip
def test_una_correccion_que_no_toca_el_plazo(frase, que):
    titulo = "Acuerdo de 15 de diciembre de 2026, por el que se corrigen errores en el de 1 de diciembre de 2026, por el que se convoca concurso."
    assert anuncio(titulo, ["Advertidos errores en el Acuerdo.", frase], "PODER JUDICIAL")["que"] == que


CORRIGE = "Resolución de 7 de diciembre de 2026, de la Subsecretaría, por la que se corrigen errores en la de 20 de noviembre de 2026, por la que se convoca proceso selectivo."


@pytest.mark.parametrize(
    "frase, que, plazo, parcial",
    [
        ("Esta resolución amplía el plazo de presentación de solicitudes en cinco días hábiles.", "abre plazo", {"mas": [5, "hábiles"]}, None),
        ("Ampliar el plazo de presentación de solicitudes para la plaza con código 098TUN26 en cinco días hábiles, desde la finalización del plazo de 10 días "
         "hábiles establecidos desde la publicación de la Resolución.", "abre plazo", {"mas": [5, "hábiles"]}, "algunas"),
        ("La presente corrección de errores amplía el plazo de presentación de solicitudes, siendo de quince días hábiles a partir del siguiente al de la "
         "publicación de la presente resolución.", "abre plazo", "15 días hábiles", None),
        (f"Ampliar en diez días hábiles el plazo de presentación de solicitudes para participar en el concurso con referencia CU26/27. Este período adicional "
         f"se contará a partir del día siguiente de la publicación de esta resolución en el {BOE}.", "abre plazo", "10 días hábiles", "algunas"),
        ("El plazo de presentación de solicitudes se amplía hasta el día 27 de enero de 2027.", "abre plazo", "fecha fija", None),
        ("Se amplía el plazo máximo de resolución y notificación del concurso, contado desde el fin de la presentación de solicitudes.", "corrige", None, None),
        ("Esta corrección no reabre el plazo de presentación de solicitudes.", "corrige", None, None),
    ],
)  # fmt: skip
def test_correcciones_que_alargan_el_plazo(frase, que, plazo, parcial):
    c = anuncio(CORRIGE, ["Advertidos errores en la Resolución.", frase], "MINISTERIO DE CULTURA")
    leido = c.get("plazo") and (c["plazo"] if "mas" in c["plazo"] else c["plazo"]["texto"])
    assert (c["que"], leido, c.get("parcial")) == (que, plazo, parcial)


def test_ampliaciones_de_otros_tramites():
    for frase in (
        "Ampliar hasta la mitad del inicialmente establecido el plazo previsto en la base 6.1 para celebrar el primer ejercicio de la oposición.",
        "Debido al gran número de instancias presentadas, se acuerda ampliar en tres meses el plazo de resolución del citado concurso.",
    ):
        assert anuncio(CORRIGE, ["Advertidos errores.", frase], "MINISTERIO DE CULTURA")["que"] == "corrige"
    reabre = f"La presente corrección de errores reabre para todos los puestos convocados en el concurso un plazo de presentación de instancias de quince días hábiles, a contar desde el día siguiente al de la publicación de la presente corrección de errores en el {BOE}."
    assert anuncio(CORRIGE, ["Advertidos errores.", reabre], "MINISTERIO DE CULTURA")["que"] == "abre plazo"


def test_un_punto_en_el_nombre_no_esconde_el_nuevo_plazo():
    frase = (
        f"Se abre un nuevo plazo de presentación de solicitudes para la Escala de Técnicos Superiores de Idiomas. Otros (Griego) de veinte días naturales "
        f"a contar desde el siguiente al de la publicación de esta resolución {BOE}."
    )  # fmt: skip
    c = anuncio(CORRIGE, ["Advertidos errores.", frase], "UNIVERSIDADES")
    assert (c["que"], c["plazo"]["texto"], c["parcial"]) == ("abre plazo", "20 días naturales", "algunas")
    otro = frase.replace("Oficial del Estado", "Oficial de Cantabria")
    assert anuncio(CORRIGE, ["Advertidos errores.", otro], "UNIVERSIDADES")["que"] == "toca el plazo"
