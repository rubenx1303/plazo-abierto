"""Convierte un anuncio del BOE (sección II.B) en datos.

Regla de la casa: lo que el anuncio no dice con claridad se queda en blanco.
"""

import datetime as dt
import difflib
import re
import unicodedata

from . import calendario, lugares
from .como import como

BOE = r"(?:Bolet[ií]n Oficial del? Estado|\bBOE\b)"

NUMEROS = {
    n: i
    for i, n in enumerate(
        ["cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce", "trece", "catorce", "quince", "dieciséis", "diecisiete", "dieciocho", "diecinueve", "veinte", "veintiuno", "veintidós", "veintitrés", "veinticuatro", "veinticinco", "veintiséis", "veintisiete", "veintiocho", "veintinueve"]
    )
} | {"un": 1, "una": 1, "veintiún": 21, "veintiuna": 21}
DECENAS = {
    n: (i + 3) * 10
    for i, n in enumerate(["treinta", "cuarenta", "cincuenta", "sesenta", "setenta", "ochenta", "noventa"])
}
CIENTOS = {"cien": 100, "ciento": 100} | {
    raiz + fin: valor
    for raiz, valor in {
        "doscient": 200, "trescient": 300, "cuatrocient": 400, "quinient": 500,
        "seiscient": 600, "setecient": 700, "ochocient": 800, "novecient": 900,
    }.items()
    for fin in ("os", "as")
}  # fmt: skip
CIFRA = r"\d{1,3}(?:\.\d{3})+|\d+"
_PALABRA = "|".join(sorted([*NUMEROS, *DECENAS, *CIENTOS, "mil"], key=len, reverse=True))
NUMERO = rf"(?:{CIFRA}|(?:{_PALABRA})(?:(?: y)? (?:{_PALABRA}))*)"


def numero(texto: str) -> int | None:
    """«Cuarenta y tres» → 43, «1.450» → 1450."""
    texto = texto.strip().lower()
    if re.fullmatch(CIFRA, texto):
        return int(texto.replace(".", ""))
    total = 0
    for palabra in texto.split():
        if palabra == "mil":
            total = (total or 1) * 1000
        elif palabra != "y":
            valor = NUMEROS.get(palabra, DECENAS.get(palabra, CIENTOS.get(palabra)))
            if valor is None:
                return None
            total += valor
    return total or None


# --------------------------------------------------------------------- plazo

_DIAS = re.compile(
    rf"\b({NUMERO}) ?(?:\(\d+\) ?)?(días?|mes(?:es)?)\b(?: (hábiles|naturales))?", re.IGNORECASE
)
_MESES = "|".join(calendario.MESES)
_FECHA = rf"(\d{{1,2}}) de ({_MESES})(?: (?:de |del )?(\d{{4}}))?"
_ENTRE = re.compile(
    rf"(?:desde el|del|a partir del|inicia(?:rá)? el|iniciándose(?: este| éste)? el|entre los|entre el|"
    rf"abierto el|\d\d:\d\d(?: horas)? del)(?: días?)? {_FECHA}"
    rf"[^.]{{0,70}}?(?:al|hasta el|finaliza(?:rá)? el|finalizando el|termina(?:rá)? el|y el|y|del)"
    rf"(?: día)? {_FECHA}",
    re.IGNORECASE,
)
_HASTA = re.compile(
    rf"(?:hasta el|finaliza(?:rá)? el|termina(?:rá)? el|concluye el|concluirá el)(?: día)? {_FECHA}",
    re.IGNORECASE,
)
_DESDE_FECHA = re.compile(rf"[^.]{{0,40}}?(?:a partir del|desde el)(?: día)? {_FECHA}", re.IGNORECASE)
_INTERESADOS = r"interesad[oa]s dispondrán de un plazo"
_PRESENTAR = re.compile(
    rf"solicit|instancia|inscri|presenta|formular sus peticiones|{_INTERESADOS}|"
    r"tomar parte|participar|participación", re.IGNORECASE
)
_SOLICITUD = re.compile(
    rf"solicitud|instancia|inscripci|formular sus peticiones|{_INTERESADOS}|tomar parte|participar", re.IGNORECASE
)
# Frases que hablan de otros plazos: recurrir, subsanar, reclamar, acreditar méritos...
_OTRO_PLAZO = re.compile(
    r"\brecurso (?:de|contencioso|potestativo|administrativo)|interpon|recurr|impugn|reposición|alegacion|reclamacion|contencioso|"
    r"toma de posesión|que hayan superado|propuest[oa]s? |adjudicación",
    re.IGNORECASE,
)
_SOLO_SOLICITUDES = re.compile(
    r"^(?:[\d.]+ )?(?:Las solicitudes|La presentación de solicitudes)\b.*"
    r"publicación de (?:esta|la presente) (?:convocatoria|resolución) en el «Boletín Oficial del Estado»",
)
_ANTES = re.compile(r"subsan|plazo máximo|antelación|anterior|al menos", re.IGNORECASE)
_LISTAS = re.compile(
    r"\blistas?\b|relación|propuesta|aprobad|admitid|calificacion|resultado|acuerdo", re.IGNORECASE
)
# «Quince días hábiles contados a partir del día siguiente al de la publicación...», sin más.
_PLAZO_SUELTO = re.compile(rf"^(?:[\d.]+ )?(?:Plazo: )?{NUMERO} (?:\(\d+\) )?días", re.IGNORECASE)
_BOLETIN = r"«([^»]*(?:Oficial|Butllet)[^»]*)»"


def _fecha(dia: str, mes: str, anio: str | None, publicado: dt.date) -> dt.date | None:
    m = calendario.MESES.index(mes.lower()) + 1
    try:
        if anio:
            return dt.date(int(anio), m, int(dia))
        f = dt.date(publicado.year, m, int(dia))
        return f if f >= publicado else dt.date(publicado.year + 1, m, int(dia))
    except ValueError:
        return None


def _frases(parrafo: str) -> list[str]:
    limpio = re.sub(r"\b(Sra?|Mgfc[oa]|Magfc[oa]|Excm[oa]|Ilm[oa]|D|Dª|Dr|Dra|Avda|Edif|Pza|Ctra|art|núm)\. ", r"\1 ", parrafo, flags=re.I)
    return re.split(r"\. (?!Este plazo)(?=[A-ZÁÉÍÓÚ¿«])", limpio)


def _desde_donde(cola: str) -> str:
    """¿Se cuenta desde el BOE, desde otro boletín, o desde el último de varios?"""
    cola = re.split(r"(?:tiene|tendrá|a los? (?:meros|solos|únicos)) ", cola)[0]
    boe = re.search(BOE, cola)
    otros = re.search(
        r"Diari Oficial|Diario Oficial|Bolet[ií]n Oficial (?!del? Estado)|Butllet|"
        r"última public|\b(?:BOJA|BOCM|DOGC|DOGV|BOPV|BOA|DOCM|BOCYL|DOG|BOP)\b",
        cola,
        re.IGNORECASE,
    )
    if boe and otros:
        return "varios"
    if boe:
        return "boe"
    if otros:
        return "otro"
    if re.search(
        r"publi\w+ (?:del? |en )?(?:anuncio de )?(?:esta|este|la presente|la|el presente|presente)? ?(?:resolución|convocatoria|orden|acuerdo)",
        cola,
        re.IGNORECASE,
    ):
        return "boe"
    return "?"


def _fecha_en_otro(cola: str, parrafos: list[str]) -> tuple[str, dt.date] | None:
    """Si el plazo cuenta desde otro boletín, el propio anuncio suele decir cuándo salió allí."""
    m = re.search(_BOLETIN, cola)
    if not m:
        return None
    fechas = set()
    for p in parrafos:
        for d in re.finditer(
            rf"{re.escape(m[0])}(?: \([A-Z]+\))?(?:,? (?:número|núm\.?|n\.º) [\w./-]+)?,? ?(?:\(?de (?:fecha )?|\(){_FECHA}", p
        ):
            fechas.add(_fecha(d[1], d[2], d[3], dt.date.min) if d[3] else None)
    fechas.discard(None)
    return (m[1], fechas.pop()) if len(fechas) == 1 else None


def plazo(parrafos: list[str], publicado: dt.date) -> dict:
    """Plazo de solicitudes: {"cierre", "texto", "seguro", "motivo"}.

    `seguro` es falso cuando la fecha es solo un mínimo o depende de otro boletín.
    """
    hallados: dict[tuple, str] = {}
    fuertes = set()
    titulos: list[str] = []  # los encabezados que preceden al párrafo («Plazo», «Solicitudes»...)
    for parrafo in parrafos:
        encabezado = " ".join(titulos[-2:])
        if len(parrafo) < 90:
            titulos.append(parrafo)
        if not re.search(r"plazo|días|\bmes\b", parrafo):
            continue
        for frase in _frases(parrafo):
            if _PLAZO_SUELTO.search(frase) and "plazo" in (encabezado + frase).lower():
                frase = f"{encabezado}. Solicitudes: {frase}"
            if not _PRESENTAR.search(frase):
                continue
            if _OTRO_PLAZO.search(frase) and not _SOLO_SOLICITUDES.search(frase):
                continue
            if "plazo" in frase.lower() and not _LISTAS.search(frase):
                abre = cierra = None
                if m := _ENTRE.search(frase):
                    abre = _fecha(m[1], m[2], m[3] or m[6], publicado)
                    cierra = _fecha(m[4], m[5], m[6], publicado)
                elif m := _HASTA.search(frase):
                    cierra = _fecha(m[1], m[2], m[3], publicado)
                if cierra and cierra >= publicado and (not abre or abre <= cierra):
                    hallados.setdefault(("fechas", abre, cierra), frase)
                    continue
            for m in _DIAS.finditer(frase):
                cantidad = numero(m[1])
                antes, cola = frase[max(0, m.start() - 90) : m.start()], frase[m.end() : m.end() + 330]
                hasta_boletin = re.split(r"«|\bBOE\b", cola)[0]
                hasta_boletin = re.sub(r"(?:del presente|de este) acuerdo", "", hasta_boletin)
                if re.search(r"^Las solicitudes .*dentro del plazo máximo de $", re.sub(r"^[\d.]+ ", "", frase[: m.start()])):
                    antes = ""  # «...se presentarán dentro del plazo máximo de quince días»: ese es
                # Nadie da uno o dos días para apuntarse: es el plazo de otro trámite.
                if not cantidad or cantidad > 90 or (cantidad < 3 and m[2].lower() != "mes") or _ANTES.search(antes):
                    continue
                if _LISTAS.search(hasta_boletin):
                    continue
                desde = _desde_donde(cola)
                # «...veinte días hábiles contados a partir del 1 de octubre de 2026»
                if (d := _DESDE_FECHA.match(cola)) and m[3] and "plazo" in antes:
                    abre = _fecha(d[1], d[2], d[3], publicado)
                    if abre and abre >= publicado:
                        fin = calendario.cierre(abre - dt.timedelta(1), cantidad, m[3].lower())
                        hallados.setdefault(("fechas", abre, fin), frase)
                        break
                if desde == "?" or not re.search(r"publi|siguiente", cola):
                    continue
                if m[2].lower().startswith("mes"):
                    unidad = "meses"
                else:
                    unidad = (m[3] or "sin aclarar").lower()
                clave = (cantidad, unidad, desde)
                hallados.setdefault(clave, cola)
                if _SOLICITUD.search(frase[max(0, m.start() - 260) : m.start()]):
                    fuertes.add(clave)
                break
    if fuertes:  # las que hablan de solicitudes justo antes de dar los días
        hallados = {k: v for k, v in hallados.items() if k in fuertes or k[0] == "fechas"}
    fijas = [k for k in hallados if k[0] == "fechas"]
    if len(fijas) == 1:
        # Una fecha escrita vale más que una cuenta, salvo que la cuenta acabe antes:
        # entonces la fecha es de otra cosa (entregar un documento, hacer una prueba...).
        cuentas = [k for k in hallados if k in fuertes and k[2] == "boe" and k[1] == "naturales"]
        antes = [k for k in cuentas if publicado + dt.timedelta(k[0] + 5) < fijas[0][2]]
        antes += [
            k for k in hallados
            if k in fuertes and k[2] == "boe" and k[1] == "hábiles"
            and publicado + dt.timedelta(k[0] * 2 + 5) < fijas[0][2]
        ]  # fmt: skip
        hallados = {k: hallados[k] for k in antes} if antes else {fijas[0]: ""}
    if len({k[:2] for k in hallados}) == 1 and len(hallados) > 1:
        # El mismo plazo dicho dos veces: se queda la versión que nombra más boletines.
        orden = ["varios", "otro", "boe"]
        mejor = min(hallados, key=lambda k: orden.index(k[2]))
        hallados = {mejor: hallados[mejor]}
    if not hallados:
        return {"motivo": "sin plazo"}
    if len(hallados) > 1:
        return {"motivo": "varios plazos"}
    clave, cola = next(iter(hallados.items()))
    if clave[0] == "fechas":
        salida = {"cierre": clave[2].isoformat(), "seguro": True, "texto": "fecha fija"}
        if clave[1] and clave[1] > publicado + dt.timedelta(1):
            salida["abre"] = clave[1].isoformat()
        return salida
    cantidad, unidad, desde = clave
    en_boe = publicado
    texto = f"{cantidad} mes" if unidad == "meses" else f"{cantidad} días {unidad}"
    salida = {"texto": texto, "seguro": desde == "boe"}
    if unidad == "sin aclarar":
        # Algunas lo dicen aparte: «todos los plazos señalados en esta convocatoria... son hábiles».
        aparte = {
            m[1] for p in parrafos
            if (m := re.search(r"plazos (?:señalados|indicados|establecidos|previstos) en (?:esta|la presente) "
                               r"convocatoria[^.]{0,60}?(hábiles|naturales)", p))
        }  # fmt: skip
        if len(aparte) == 1:
            unidad = aparte.pop()
            salida["texto"] = f"{cantidad} días {unidad}"
    if unidad == "sin aclarar":
        # Por ley serían hábiles (artículo 30.2), pero se da la fecha que no hace llegar tarde.
        salida |= {"texto": f"{cantidad} días", "seguro": False, "motivo": "no aclara qué días"}
        unidad = "naturales"
    if desde == "otro":
        salida["motivo"] = "cuenta desde otro boletín"
        otro = _fecha_en_otro(cola, parrafos)
        # Una fecha muy anterior es la de otra cosa (la oferta de empleo, por ejemplo).
        if not otro or not -45 <= (otro[1] - publicado).days <= 0:
            return salida
        salida["desde"] = f"{otro[0]}, {otro[1].isoformat()}"
        publicado = otro[1]
    elif desde == "varios":
        salida["motivo"] = "cuenta desde el último boletín"
    try:
        cierra = calendario.cierre(publicado, cantidad, unidad)
    except calendario.SinCalendario:
        return {"texto": texto, "seguro": False, "motivo": "sin calendario"}
    if cierra >= en_boe:
        salida["cierre"] = cierra.isoformat()
    else:  # no tendría sentido anunciarla ya cerrada: el plazo cuenta desde otra publicación
        salida.pop("desde", None)
    return salida


# --------------------------------------------------------------- plazas y grupo

_LINEA = re.compile(
    rf"^\W*({NUMERO}) (plazas?|puestos?) (?:de |del )?(.+?)\.?$", re.IGNORECASE | re.DOTALL
)
_FIN_PUESTO = re.compile(
    r",? (?:perteneciente|de la plantilla|en régimen|vacante|mediante|correspondiente)|"
    r", (?:por el sistema|en turno|en plaza|de personal laboral)| por el sistema|, en turno",
    re.IGNORECASE,
)


def grupo_por_escala(texto: str) -> str | None:
    """Grupo que corresponde a la escala y subescala, solo si no admite dudas."""
    t = lugares.llano(texto)
    escala = re.search(r"subescala ([\w/ ]+?)(?: y clase ([\w ]+?))?(?:,|\.|$| por | en turno)", t)
    if not escala:
        return None
    sub, clase = escala[1].strip(), (escala[2] or "").strip()
    general = "escala de administracion general," in t
    if sub == "tecnica":
        if clase in ("superior", "media", "auxiliar"):
            return {"superior": "A1", "media": "A2", "auxiliar": "C1"}[clase]
        return "A1" if general and not clase else None
    if sub == "gestion" and clase in ("", "media"):
        return "A2"
    if sub == "administrativa" and not clase:
        return "C1"
    if sub == "auxiliar" and general and clase in ("", "auxiliar"):
        return "C2"
    if sub == "subalterna" and not clase:
        return "E"
    return None


def _accesos(texto: str) -> list[str]:
    t = lugares.llano(texto)
    salida = []
    if re.search(r"turno libre|turnos? (?:general|abierto)|acceso libre|libre/|concurrencia libre|oposicion libre|"
                 r"plazas de formacion sanitaria|"
                 r"(?:ingreso|acceso) directo", t):
        salida.append("libre")
    if "discapacidad" in t and re.search(r"turno reservado|turno de reserva", t):
        salida.append("discapacidad")
    if re.search(r"promocion interna|turno restringido|promocion horizontal|directo y promocion", t):
        salida.append("interna")
    if "movilidad" in t:
        salida.append("movilidad")
    return salida


def _puesto_limpio(texto: str) -> str:
    texto = re.split(_FIN_PUESTO, texto, maxsplit=1)[0]
    texto = re.sub(r"^(?:una )?plazas? de ", "", " ".join(texto.split()).strip(" ,.;:"))
    return texto[:1].upper() + texto[1:]


# Profesiones que por ley exigen título universitario, y las dos categorías de oficina que en
# todas las plazas con escala caen siempre en el mismo grupo. La policía local se queda fuera a
# propósito: el título que se pide depende de la comunidad.
_UNIVERSITARIAS = re.compile(
    r"(?:(?:escala de |tecnic[oa](?:/a)? )?titulad[oa]s?(?:/a)? (?:universitari|superior|medi[oa]|de grado|de escuelas tecnicas)|arquitect|ingenier|trabajador(?:a|/a)? social|educador(?:a|/a)? social|psicolog|enfermer|"
    r"medic[oa]\b|veterinari|fisioterapeut|logoped|abogad|letrad|farmaceutic|geriatr|"
    r"asesor(?:/a|a)? juridic|(?:tecnic[oa](?:/a)? )?psicolog|"
    r"tecnic[oa](?:/a)? de administracion general\b|(?:escala|cuerpo) de gestion\b|"
    r"cuerpos? de (?:maestr|profesores y profesoras de ensenanza secundaria y maestr)|"
    r"subescala de (?:secretaria|intervencion))"
)


def estudios_por_profesion(puesto: str) -> str | None:
    p = lugares.llano(puesto)
    if _UNIVERSITARIAS.match(p):
        return "uni"
    if re.match(r"(?:escala )?auxiliar(?:es)?[ -]administrativ", p):
        return "eso"
    if re.match(r"administrativ[oa](?:/a)?(?: (?:de administracion general|personal|intervencion(?: tesoreria)?))?$|escala (?:administrativa|de administrativos)$", p):
        return "bach"
    return None


def lineas_locales(parrafos: list[str], por: str | None) -> list[dict]:
    salida = []
    for p in parrafos:
        if re.match(r"(?:En (?:el|la) |El plazo|Los sucesivos|Se ha|Dichas|Se abre|Advertid)", p):
            continue
        m = _LINEA.match(p)
        if not m or not (n := numero(m[1])):
            continue
        linea = {"n": n, "puesto": _puesto_limpio(m[3])}
        grupo = grupo_por_escala(p)
        if grupo == "A1" and re.match(r"(?:arquitect|ingenier)\w*(?:/a)? tecnic", lugares.llano(linea["puesto"])):
            grupo = None  # el anuncio lo pone en la clase superior, que no es la de esa titulación
        # Un administrativo en la escala técnica: el anuncio se contradice y no se afirma nada.
        dudoso = grupo in ("A1", "A2") and re.match(r"administrativ", lugares.llano(linea["puesto"]))
        if grupo and not dudoso:
            linea |= {"grupo": grupo, "deducido": True}
        elif not grupo and (nivel := estudios_por_profesion(linea["puesto"])):
            linea |= {"estudios": nivel, "deducido": True}
        if "laboral" in p.lower():
            linea["laboral"] = True
        if s := re.search(r"por el sistema de (concurso[- ]oposición|oposición|concurso)", p, re.I):
            linea["sistema"] = s[1].lower().replace(" ", "-")
        linea["acceso"] = [por] if por else _accesos(p)
        # «…, promoción interna, …, en turno libre»: la coletilla no abre la plaza a todo el mundo.
        if "interna" in linea["acceso"]:
            linea["acceso"] = [a for a in linea["acceso"] if a not in ("libre", "discapacidad")]
        salida.append(linea)
    return salida


# ------------------------------------------------------------- resto de anuncios

_CONVOCA = re.compile(r"(?:por )?\b(?:la|el) que (?:se )?(?:[^,.]{0,140}? y )?(?:se )?(?:convocan?\b|"
                      r"publica (?:la )?convocatoria|publican (?:las )?convocatorias|"
                      r"(?<= y )(?:la )?convocatorias? (?:de|del) |[^.]{0,90}, y convocatorias específicas|anuncia[n]? (?:la )?convocatoria|"
                      r"da publicidad a la convocatoria)", re.IGNORECASE)  # fmt: skip
_CAMBIA = re.compile(
    r"por (?:la|el) que(?:, en (?:estimación|ejecución)[^,]{0,80},)? (?:se )?(?:publica la )?(modificación|corrigen?|modifican?|rectifican?|amplían?|amplia|prorrogan?|"
    r"dejan? sin efecto|anulan?|suspenden?|reabren?|abren?)|corrección de err|"
    r", de (?:corrección|rectificación|modificación|ampliación)|se abre (?:un )?nuevo plazo|"
    r"se (?:amplía|prorroga|reabre) (?:el )?plazo",
    re.IGNORECASE,
)
_LOCAL = re.compile(r"referentes? a (?:la|las) convocatorias?", re.IGNORECASE)


def clase(titulo: str) -> str | None:
    """«convocatoria», «cambio» o nada (listas de aprobados, tribunales, etc.)."""
    if _CAMBIA.search(titulo[:420]):
        primero = _CONVOCA.search(titulo)
        if not primero or _CAMBIA.search(titulo).start() < primero.start():
            return "cambio"
    if _CONVOCA.search(titulo):
        # «por la que se publica la relación... convocado por»: manda lo primero.
        for inicio in re.finditer(r"(?<!\ba )(?:por )?\b(?:la|el) que ", titulo, re.IGNORECASE):
            return "convocatoria" if _CONVOCA.match(titulo, inicio.start()) else None
    if _LOCAL.search(titulo):
        return "convocatoria"
    return None


ESTUDIOS_GRUPO = {"A1": "uni", "A2": "uni", "B": "fps", "C1": "bach", "C2": "eso", "E": "nada"}

_TITULACION = re.compile(
    r"(?:posesión|condiciones de obtener|obtención|posean|poseer|obtener)[^.]{0,130}?"
    r"(?:\bdel? |\bla |\bel |\blos |\balgun[oa] de los siguientes )?"
    r"(?:t[ií]tulos?|titulación|titulaciones|nivel de titulación)\b",
    re.IGNORECASE,
)


def estudios_del_texto(parrafos: list[str]) -> str | None:
    """Nivel de estudios que piden las bases. Nada si no se ve claro."""
    for p in parrafos:
        if not (m := _TITULACION.search(p)):
            continue
        t = lugares.llano(p[m.start() :])
        if re.search(r"siguientes titulaciones|titulos? que a continuacion|titulacion(?:es)? siguientes?", t[:250]):
            return None
        t = re.split(r"se entendera|en el caso de|a estos efectos|homologacion|asimismo", t)[0]
        if len(t) > 700:
            t = t[:700]
        universidad = re.search(
            r"licenciad|licenciatura|diplomad|ingenier|arquitect|\bgrado (?:en|o|universitario|correspondiente)|"
            r"o grado\b|doctor|titulo(?: universitario)?(?: oficial)? de grado|universitari", t
        )  # fmt: skip
        eso = re.search(r"secundaria obligatoria|graduado escolar|\beso\b|primer grado", t)
        bachiller = re.search(r"bachiller|\btecnico o\b|segundo grado|grado medio", t)
        superior = re.search(r"tecnic[oa]/?[oa]? superior|grado superior|superior de formacion", t)
        if universidad:
            return "uni" if not (eso or bachiller) else None
        if superior and not (eso or bachiller):
            return "fps"
        if bachiller and not eso:
            return "bach"
        if eso and not bachiller:
            return "eso"
        if eso and bachiller:
            return None
    return None


_GENERICO = re.compile(
    r"^(?:personal|cuerpos? de la administración general|cuerpos de funcionarios|procedimientos|"
    r"pruebas selectivas|procesos selectivos|especialidades|cuerpos docentes|funcionarios de|"
    r"escala de funcionarios|tribunal|cuerpos y escalas)",
    re.IGNORECASE,
)


def nombre_puesto(titulo: str, epigrafe: str) -> str:
    if not _GENERICO.search(epigrafe):
        return epigrafe
    t = " ".join(titulo.split()).rstrip(".")
    if "cuerpos docentes universitarios" in t:
        return "Profesorado universitario"
    inicio = _CONVOCA.search(t)
    t = t[inicio.end() :] if inicio else t
    for patron in (
        r"\bplazas de (formación sanitaria especializada)",
        r"(habilitación de carácter nacional, Subescala .+)",
        r"\b(?:plazas?|puestos?) de personal laboral (?:fijo )?(?:de|en) (?:la|las) categorías? (?:profesional(?:es)? )?(?:de )?(.+)",
        r"\bcategorías? (?:profesional(?:es)? )?de (.+)",
        r"\b((?:Escalas?|Cuerpos?|Subescalas?|Especialidad)\b.+)",
        r"\b(cuerpos? de (?:Profesor|Maestr|Catedr).+)",
        r"\b(?:plazas?|puestos?)(?: de trabajo)? de (.+)",
        r"\b(personal laboral.*)",
    ):
        if m := re.search(patron, t):
            hallado = m[1]
            break
    else:
        return epigrafe
    if s := re.search(r"habilitación de carácter nacional, (Subescala .+)", hallado):
        hallado = f"{s[1]} (habilitación nacional)".replace(", categoría de ", ", ")
    hallado = re.sub(r"^(?:la|el|las|los) ", "", hallado, flags=re.IGNORECASE)
    cual = "puesto" if re.search(r"\bpuesto de trabajo", titulo) else "puestos"
    hallado = re.sub(r"^trabajo\b", f"{cual} de trabajo", hallado)
    hallado = re.split(r", (?:sujet|convocad|por el sistema|mediante|y se |para |en el marco)| por el sistema", hallado)[0]
    hallado = re.sub(r"(,| y| e) de(?: la| las)? (?=[A-ZÁÉÍÓÚ])", r"\1 ", hallado).strip(" ,.")
    return hallado[:1].upper() + hallado[1:]


def _n(patron: str, texto: str) -> int | None:
    m = re.search(patron, texto, re.IGNORECASE)
    return numero(m[1]) if m else None


_TURNOS = {
    "libre": r"(?:tur?no|sistema|acceso)(?: general)?(?: de)?(?: acceso)? libre",
    "interna": r"promoción interna",
}
# Cuerpos generales de la Administración del Estado, que se convocan juntos.
_CUERPOS_AGE = {
    "Auxiliar": ("Cuerpo General Auxiliar de la Administración del Estado", "C2"),
    "Administrativo": ("Cuerpo General Administrativo de la Administración del Estado", "C1"),
    "Auxiliares de Informática": ("Cuerpo de Técnicos Auxiliares de Informática", "C1"),
    "Cuerpo de Gestión de la Administración Civil del Estado": (None, "A2"),
    "Cuerpo de Gestión de Sistemas e Informática": (None, "A2"),
}


_CUPO = re.compile(rf"[a-h]\) [^()]{{3,60}}\(({CIFRA})\) plazas? ((?:para (?:los |las )?|libres).*)")


_EN_NOTA = re.compile(
    rf"(?P<libre>tun?r?no libre|acceso libre)|(?P<interna>promoción interna|turno restringido)|"
    rf"(?P<discapacidad>turno (?:de )?discapacidad)|(?P<movilidad>turno (?:de )?movilidad)|\b(?P<n>{CIFRA}|una) (?:plaza+|puesto)s?\b",
    re.IGNORECASE,
)


def plazas_de_la_nota(nota: str) -> dict[str, int]:
    """Suma las plazas del resumen del BOE, separadas por turno («» si aún no ha dicho ninguno)."""
    suma: dict[str, int] = {}
    turno = ""
    for m in _EN_NOTA.finditer(nota):
        if m["n"]:
            suma[turno] = suma.get(turno, 0) + (numero(m["n"]) or 0)
        else:
            turno = m.lastgroup
    return suma


def lineas_generales(titulo: str, epigrafe: str, nota: str, parrafos: list[str]) -> list[dict]:
    """Puestos de los anuncios que no son de ayuntamientos."""
    puesto = nombre_puesto(titulo, epigrafe)
    base: dict = {"puesto": puesto}
    if re.search(r"personal laboral", titulo + epigrafe, re.IGNORECASE):
        base["laboral"] = True
    grupos = set(re.findall(r"[Ss]ubgrupo (A1|A2|C1|C2)\b", nota + " " + titulo))
    if not grupos:
        for p in parrafos[:40]:
            if m := re.search(
                r"(?:Cuerpo|Escala)[^.;]{0,140}?,? \(?(?:del? |pertenecientes? al |clasificad[ao] en el )?"
                r"[Ss]ubgrupo (A1|A2|C1|C2)\b", p):  # fmt: skip
                if "promoción" not in p[: m.end()] and "funcionari" not in p[m.end() : m.end() + 60]:
                    grupos.add(m[1])
    grupo = {"grupo": grupos.pop()} if len(grupos) == 1 else {}
    if not grupo and not grupos and puesto.count(",") < 3 and (e := estudios_del_texto(parrafos)):
        grupo = {"estudios": e}
    elif not grupo and not grupos and (
        ("," not in puesto or re.match(r"Subescala|Cuerpos? de (?:Maestr|Prof)|Escala de Titulados", puesto))
        and (e := estudios_por_profesion(puesto) or ("uni" if "Grupo Profesional Titulado/a Universitario" in nota else None))
    ):
        grupo = {"estudios": e, "deducido": True}

    # Varios cuerpos en una sola convocatoria.
    if len(re.findall(r"Turno libre:? \d", nota)) > 1:
        salida = []
        trozos = re.finditer(
            rf"([A-ZÁÉÍÓÚ][^.:]+): Turno libre:? ({CIFRA}) plazas?\.?(?: Promoción interna:? ({CIFRA}) plazas?)?", nota
        )  # fmt: skip
        for m in trozos:
            nombre, g = _CUERPOS_AGE.get(m[1].strip(), (None, None))
            comun = {"puesto": nombre or m[1].strip()} | ({"grupo": g} if g else {})
            salida.append(comun | {"n": numero(m[2]), "acceso": ["libre"]})
            if m[3]:
                salida.append(comun | {"n": numero(m[3]), "acceso": ["interna"]})
        if salida:
            return salida

    cuerpo = " ".join(parrafos[:60])
    en_nota = plazas_de_la_nota(nota)
    cuantas = {}
    for acceso, patron in _TURNOS.items():
        cuantas[acceso] = (
            en_nota.get(acceso)
            or (acceso == "libre" and _n(rf"\b({CIFRA})\)? plazas? libres", cuerpo))
            or _n(rf"\b({NUMERO}) (?:plazas? )?(?:para el ingreso )?(?:por|de|en|para)(?: el)? (?:turno de |sistema de )?{patron}", cuerpo)
        )  # fmt: skip
    dichos = _accesos(titulo + ". " + nota)
    if not dichos and "libre" in _accesos(" ".join(parrafos[:12])):
        dichos = ["libre"]  # que el texto nombre la promoción interna no quiere decir que lo sea
    aparte = [
        base | grupo | {"n": en_nota.pop(turno), "acceso": [turno]}
        for turno in ("discapacidad", "movilidad") if en_nota.get(turno)
    ]  # fmt: skip
    total = sum(en_nota.values()) or _n(rf"número total de plazas convocadas es de ({NUMERO})", cuerpo)
    if "libre" in dichos and "interna" in dichos:
        if cuantas["libre"] and cuantas["interna"]:
            return [base | grupo | {"n": cuantas[a], "acceso": [a]} for a in ("libre", "interna")] + aparte
        return [base | grupo | ({"n": total} if total else {}) | {"acceso": ["libre", "interna"]}] + aparte
    if not aparte and re.search(r"plazas? reservadas? (?:a|para) (?:las )?personas (?:con|que acrediten) discapacidad", titulo):
        dichos = ["discapacidad"]
    acceso = dichos[:1]
    # Cupos enumerados («a) 1.296 plazas para militares... c) 1.704 plazas libres»): el resumen
    # del BOE a veces solo recoge el primero.
    cupos = [m for p in parrafos[:40] if (m := _CUPO.match(p))]
    if len(cupos) > 1 and total == numero(cupos[0][1]) and any("libres" in m[2] for m in cupos):
        return [
            base | grupo | {"n": numero(m[1])} | (
                {"acceso": ["libre"]} if "libres" in m[2]
                else {"acceso": ["reservada"], "puesto": f"{puesto} ({m[2].split(' que ')[0].strip(' .')})"}
            )
            for m in cupos
        ]  # fmt: skip
    if total and (m := re.search(rf"cubrir {total} plazas de [^.;]{{0,90}}? y ({CIFRA}) de ", cuerpo)):
        total += numero(m[1])
    n = (en_nota.get(acceso[0]) if acceso else None) or total or (cuantas.get(acceso[0]) if acceso else None)
    if not n and re.search(r"\b(?:de|a|para) (?:una )?plaza (?:de|vinculada)|\bde puesto de trabajo", titulo):
        n = 1
    if aparte and not n and acceso in ([], aparte[0]["acceso"]):
        return aparte
    return [base | grupo | ({"n": n} if n else {}) | {"acceso": acceso}] + aparte


# ---------------------------------------------------------------------- anuncio


def entidad_local(titulo: str) -> str:
    m = re.search(
        r"\d{4}, (?:conjunta )?(?:(?:del|de la|de los|de las|de l'|de)\b ?)?(.+?)(?:, |(?<=\)) )(?:referentes? a|por la que|de "
        r"(?:corrección|rectificación|modificación|ampliación))",
        titulo,
    )
    return m[1] if m else ""


def sin_provincia(entidad: str) -> str:
    return re.sub(r" ?\([^)]*\)", "", entidad)


def _solo_funcionarios(titulo: str, epigrafe: str) -> str | None:
    t = lugares.llano(titulo + " " + epigrafe)
    if "cuerpos docentes universitarios" in t or "profesorado permanente" in t:
        return "docente"
    # El epígrafe del sumario a veces no casa con el título, que es el que manda.
    if re.search(r"libre (?:de )?designacion", lugares.llano(titulo) if "concurso especifico" in t else t):
        return "designación"
    if "cambio de regimen juridico" in t and "acceso libre" not in t:
        return "concurso"
    if re.search(r"acceso libre|turno libre|concurso-oposicion|(?:para|convoca) (?:el |su )?ingreso\b", t):
        return None  # la palabra «concurso» o el nombre del organismo no la convierten en un traslado
    if re.search(
        r"provision de la presidencia|plazas? de magistrad|destinos vacantes|concurso (?:ordinario|especifico)|"
        r"traslados|director[ea]s y directoras|vocales|miembro nacional|\bterna\b|candidatura|"
        r"obtencion de la especialidad|magistrado/a de enlace|"
        r"concurso[^,]{0,60}(?:provision|proveer|traslado|puestos? de trabajo)|sistema de concurso\b|"
        r"\. concursos|jurisdiccion militar|para proveer registros|provision de (?:plazas? de )?notari|provision de puestos?",
        t,
    ):
        return "concurso"
    return None


_TOCA = re.compile(
    r"nuevo plazo|ampliación del per[ií]odo para la presentación|(?:reapertura|reabr\w+)[^.;]{0,90}?\bplazo\b|(?:ampl[ií]a\w*|prorrog\w+|prórroga)[^.;]{0,90}?\bplazo\b(?! máximo)|"
    r"\bplazo\b[^.;]{0,60}(?:se (?:amplía|prorroga)|queda (?:ampliado|prorrogado))", re.IGNORECASE,
)  # fmt: skip
_NO_TOCA = re.compile(
    r"\bno (?:se )?(?:supone|implica|conlleva|abren?|reabren?|altera|modifica|amplía|afecta|resulta|procede)\b[^.]*\bplazo|"
    r"plazo (?:de \w+ días \w+[^.]{0,120}|previsto .{0,40}?)?para (?:subsanar|alegar|resolver|aprobar|celebrar|dictar)|"
    r"plazo (?:máximo )?(?:de|para la) resolución|nuevo plazo[^.]{0,300}\bsubsan", re.IGNORECASE,
)  # fmt: skip
_PARA_ALGUNAS = re.compile(
    r"con (?:referencia|código)|puestos? (?:con )?número|para la plaza (?:con|n)|para la Escala de|para determinadas|"
    r"para aquellas personas|para las? plazas? convocadas? con la categoría", re.IGNORECASE,
)  # fmt: skip


def _toca_solicitudes(parrafo: str) -> bool:
    """Si el párrafo de una corrección abre o alarga el plazo de solicitudes, y no el de otro trámite."""
    return bool(
        _TOCA.search(parrafo)
        and re.search(r"solicitud|instancia|candidatura|participa|base", parrafo, re.IGNORECASE)
        and not _NO_TOCA.search(parrafo)
    )


def _dias_de_mas(parrafo: str, publicado: dt.date) -> dict | None:
    """«Amplía el plazo en cinco días hábiles»: se suman al cierre que ya tenía, salvo que diga otra cosa."""
    m = re.search(rf"\b(en|por|contar los|de) ({_PALABRA}|\d+) días (hábiles|naturales)(.*)", parrafo, re.IGNORECASE)
    if not m:
        return None
    dias, unidad = numero(m[2]), m[3].lower()
    if "finalización del plazo" in m[4] or not re.search(r"siguiente [^.]*publicación", m[4]):
        return {"mas": [dias, unidad]} if m[1].lower() in ("en", "por") else None
    if not re.search(rf"publicación de (?:esta|la presente) (?:[^.«]*«?{BOE}|resolución de corrección de errores\.)", m[4], re.I):
        return None
    try:
        cierra = calendario.cierre(publicado, dias, unidad)
    except calendario.SinCalendario:
        return None
    return {"texto": f"{dias} días {unidad}", "seguro": True, "cierre": cierra.isoformat()}


def leer(pagina: dict, departamento: str, epigrafe: str) -> dict | None:
    """Los datos de una convocatoria o de un cambio, a partir de lo que devuelve `pagina.leer`."""
    titulo, publicado, parrafos = pagina["titulo"], pagina["fecha"], pagina["parrafos"]
    tipo = clase(titulo)
    if not tipo:
        return None
    anuncio: dict = {"id": pagina["id"], "fecha": publicado.isoformat(), "titulo": titulo}
    if parrafos and re.match(
        r"Se deja sin efecto|Advertidos? error|En el «Boletín Oficial del Estado» (?:número|núm)", parrafos[0]
    ):
        tipo = "cambio"

    if tipo == "cambio":
        citados = [r["a"] for r in pagina["anteriores"] if r["a"]] + _citados(titulo, parrafos)
        anuncio["cambia"] = [c for c in dict.fromkeys(citados) if c != anuncio["id"]]
        if departamento == "ADMINISTRACIÓN LOCAL":
            anuncio["organismo"] = sin_provincia(entidad_local(titulo))
        verbos = " ".join([titulo, *parrafos[:1]] + [r["que"] for r in pagina["anteriores"]])
        nuevo = [p for p in [titulo, *parrafos] if _toca_solicitudes(p)]
        anuncio["que"] = "corrige"
        if re.search(r"deja(?:n)? sin efecto|anula", verbos, re.IGNORECASE):
            parcial = any(re.search(r"respecto de l", p) for p in parrafos)
            anuncio["que"] = "retira en parte" if parcial else "retira"
        elif mas := next(filter(None, (_dias_de_mas(p, publicado) for p in nuevo)), None):
            anuncio |= {"que": "abre plazo", "plazo": mas}
        elif nuevo and "cierre" in (p := plazo(nuevo, publicado)):
            anuncio |= {"que": "abre plazo", "plazo": p}
        elif nuevo:
            anuncio["que"] = "toca el plazo"
        if anuncio["que"] == "abre plazo":
            if any(_PARA_ALGUNAS.search(p) for p in nuevo):
                anuncio["parcial"] = "algunas"
            elif any(re.search(r"exclusivamente|(?:que son|sean) objeto de", p) for p in nuevo):
                anuncio["parcial"] = True
        if pares := sustituciones(parrafos):
            anuncio["sustituye"] = pares
        return anuncio

    solo = _solo_funcionarios(titulo, epigrafe)
    if departamento == "ADMINISTRACIÓN LOCAL":
        entidad = entidad_local(titulo)
        anuncio["ambito"] = "local"
        anuncio["organismo"] = sin_provincia(entidad)
        anuncio["provincia"] = lugares.de_entidad(entidad)
        if any("proveer por libre designación" in p for p in parrafos):
            solo = "designación"
        elif any("proveer por concurso:" in p for p in parrafos):
            solo = "concurso"
        anuncio["puestos"] = lineas_locales(parrafos, solo)
        if b := bases(parrafos):
            anuncio["bases"] = b
    else:
        nota = " ".join(pagina["notas"])
        if departamento == "UNIVERSIDADES":
            m = re.search(r"((?:Universi(?:dad|tat|dade))\b.+?)(?:, por | y (?:el|la) |, referente)", titulo)
            anuncio["ambito"] = "universidad"
            anuncio["organismo"] = m[1] if m else "Universidad"
            anuncio["provincia"] = lugares.de_universidad(anuncio["organismo"])
        elif re.match(r"COMUNI", departamento):
            anuncio["ambito"] = "autonómico"
            anuncio["organismo"] = nombre_propio(departamento)
            anuncio["provincia"] = None
        else:
            anuncio["ambito"] = "estado"
            anuncio["organismo"] = nombre_propio(departamento)
            anuncio["provincia"] = None
        if _LOCAL.search(titulo) and (lineas := lineas_locales(parrafos, solo)):
            anuncio["puestos"] = lineas
        else:
            anuncio["puestos"] = lineas_generales(titulo, epigrafe, nota, parrafos)
            if solo:
                for linea in anuncio["puestos"]:
                    linea["acceso"] = [solo]
                    if solo != "docente":
                        for dato in ("grupo", "estudios", "deducido"):
                            linea.pop(dato, None)
        if c := como(parrafos):
            anuncio["como"] = c
        if "enlace" not in c and (b := bases(parrafos, r", se han? publicado")):
            anuncio["bases"] = b
    anuncio["plazo"] = p = plazo(parrafos, publicado)
    # Muchos ministerios y universidades declaran inhábil agosto en una resolución aparte.
    if (
        anuncio["ambito"] != "local" and p.get("seguro") and "hábiles" in p["texto"]
        and p["cierre"][5:7] in ("08", "09") and p["cierre"] > f"{publicado.year}-08-02"
        and publicado < dt.date(publicado.year, 8, 31)
    ):  # fmt: skip
        p |= {"seguro": False, "motivo": "agosto puede no contar"}
    return anuncio


# ------------------------------------------------------- «donde dice… debe decir…»

_DONDE_DICE = re.compile(
    r"donde dice:?\s*([«“\"][^\n]+?)[,;]?\s*debe decir:?\s*([«“\"][^\n]+?)\s*(?=\n|$)", re.IGNORECASE
)
_SIN_TILDE = {"dias": "días", "habiles": "hábiles", "oposicion": "oposición", "promocion": "promoción"}
_COMILLAS = "«»“”\""


def sustituciones(parrafos: list[str]) -> list[tuple[str, str]]:
    """Lo que una corrección manda cambiar, como pares (texto equivocado, texto bueno)."""
    pares = []
    for malo, bueno in _DONDE_DICE.findall("\n".join(parrafos)):
        malo, bueno = (t.strip(" .,;" + _COMILLAS) for t in (malo, bueno))
        for mal, bien in _SIN_TILDE.items():
            bueno = re.sub(rf"\b{mal}\b", bien, bueno)
        if malo and bueno and malo != bueno:
            pares.append((malo, bueno))
    return pares


_PARECIDO = 0.97


def _patron(texto: str) -> re.Pattern:
    """El texto palabra por palabra, sin exigir la misma puntuación, tildes, mayúsculas ni cifras."""
    palabras = []
    for palabra in re.findall(r"\w+", lugares.llano(texto)):
        escrita = [lugares.llano(k) for k, v in NUMEROS.items() if palabra == str(v)]
        n = next((v for k, v in NUMEROS.items() if lugares.llano(k) == palabra and v > 1), None)
        palabras.append("(?:" + "|".join([palabra, *escrita, *([str(n)] if n else [])]) + ")")
    return re.compile(r"\b" + r"\W{1,4}".join(palabras) + r"\b(?!-\w)")


def _sustituir(texto: str, patron: re.Pattern, bueno: str) -> str:
    """Cambia en el texto lo que el patrón encuentra en su versión sin tildes."""
    llano = lugares.llano(texto)
    if len(llano) != len(texto):
        return texto
    for m in reversed(list(patron.finditer(llano))):
        texto = texto[: m.start()] + bueno + texto[m.end() :]
    return texto


def corregir(pagina: dict, pares: list[tuple[str, str]]) -> dict:
    """El anuncio original con las sustituciones hechas."""
    textos = [unicodedata.normalize("NFC", t).strip() for t in (pagina["titulo"], *pagina["parrafos"])]
    for malo, bueno in pares:
        bueno = re.sub(r"[“\"](?=\w)", "«", bueno)
        bueno = re.sub(r"(?<=\w)[”\"]", "»", bueno)
        patron = _patron(malo)
        donde = [i for i, t in enumerate(textos) if patron.search(lugares.llano(t))]
        # Un trozo corto repetido en varias plazas no deja claro cuál se corrige.
        if len(donde) == 1 or (len(malo) > 15 and donde):
            for i in donde:
                textos[i] = _sustituir(textos[i], patron, bueno)
        elif not donde and malo.startswith("Resolución de ") and "del " in bueno:
            textos[0] = bueno
        elif not donde and len(malo) > 60:
            # La corrección no copia el párrafo al pie de la letra, pero solo puede ser uno.
            parecidos = [i for i, t in enumerate(textos) if _parecido(malo, t) > _PARECIDO]
            if len(parecidos) == 1:
                textos[parecidos[0]] = bueno + "."
    return pagina | {"titulo": textos[0], "parrafos": textos[1:]}


def _parecido(a: str, b: str) -> float:
    a, b = lugares.llano(a), lugares.llano(b)
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def diferencias(pagina: dict, pares: list[tuple[str, str]], departamento: str) -> dict:
    """Qué datos de la convocatoria cambian al aplicarle una corrección."""
    antes = leer(pagina, departamento, "")
    despues = leer(corregir(pagina, pares), departamento, "")
    if not antes or not despues or "cambia" in antes or "cambia" in despues:
        return {}
    for _, bueno in pares:
        if len(set(re.findall(rf"({NUMERO}) días (hábiles|naturales) a contar", bueno))) > 1:
            despues["plazo"] = {"motivo": "varios plazos"}
    return {
        k: despues[k]
        for k in ("organismo", "provincia", "puestos", "plazo", "bases", "como")
        if despues.get(k) and despues[k] != antes.get(k)
    }


def _citados(titulo: str, parrafos: list[str]) -> list[str]:
    return list(dict.fromkeys(re.findall(r"BOE-A-\d{4}-\d+", " ".join([titulo, *parrafos]))))


_MINUSCULAS = {"de", "del", "la", "las", "los", "y", "el", "para", "con", "e"}


def bases(parrafos: list[str], sigue: str = "") -> dict | None:
    """En qué boletín están las bases: «En el «Boletín…» número 235, de 4 de diciembre de 2026…»."""
    for p in parrafos:
        if m := re.search(r"En el «([^»]+)»(?: número ([\w.]+))?, de (\d+ de \w+ de \d{4})" + sigue, p):
            return {"boletin": m[1].strip(), "fecha": m[3]} | ({"numero": m[2]} if m[2] else {})
    return None


def nombre_propio(texto: str) -> str:
    palabras = texto.lower().split()
    return " ".join(
        p if i and p in _MINUSCULAS else p[:1].upper() + p[1:] for i, p in enumerate(palabras)
    )
