"""Saca del texto del anuncio dónde y cómo se presenta la solicitud.

Solo se apunta lo que el anuncio dice con todas las letras. Si no lo dice, el campo no sale y la web
manda a leer el anuncio: es preferible eso a mandar a alguien a una página que no es.
"""

import re
from urllib.parse import urlsplit

_ENLACE = re.compile(r"(?:https?://|www\.|(?<![\w@./])(?:sede|ips|seu)\.[\w-]+\.|(?<![\w@./])(?=administracion\.gob\.es))"
    r"[^\s»«\"”“)(<>\[\]]+",
    re.I,)
_DOMINIO = re.compile(r"[a-z0-9.-]+\.(?:es|cat|gal|eus|eu|edu|org|com|net|online)", re.I)
_COLA = ".,;:'’–-"

_SOLICITUD = re.compile(
    r"solicitud|instancia|inscripci[oó]n|inscrib|participar|tomar parte|formar parte", re.I
)
_PRESENTAR = re.compile(
    r"\bpresent(?:ar|ad|aci)|cumpliment|formaliz|inscrib|inscripci[oó]n|\bremit|\bdirig|\btramit|realiz|efect[uú]|"
    r"\brellen|registr|solicitar",
    re.I,
)
# Frases que hablan de la solicitud pero no de cómo se presenta: listas, recursos, subsanaciones, excepciones…
_OTRA_COSA = re.compile(
    r"subsan|recursos?\b(?! humanos)|reclamaci|alegaci|incidencia|manual|gu[ií]a|instrucciones (?:para|en)|\blistas?\b|\blistados?\b|"
    r"relaci[oó]n (?:provisional|definitiva|de (?:personas |aspirantes )?admitid)|nombramiento|toma de posesi|"
    r"notificaci|devoluci|justificante|excepcional|no (?:pueda|puedan|dispong|tengan|posean) |"
    r"se publicar|publicar[aá]|ser[aá]n? publicad|har[aá]n? p[uú]blic|consultar|informaci[oó]n (?:adicional|sobre|relativa)|"
    r"requisitos t[eé]cnicos|protecci[oó]n de datos|tratamiento de|desistir|renuncia|adaptaci|fase de concurso|"
    r"superad|superen|entrega de m[eé]ritos|destinos?\b.{0,40}adjudicad|certificad[oa]s? de m[eé]ritos|"
    r"tribunal(?:es)? (?:calificador|tendr)|cita previa|tel[eé]fono de|ayuda|vida laboral|curr[ií]cul|certificados? admitid|"
    r"n[uú]mero de la seguridad social|identificador|reg[ií]strate",
    re.I,
)
_MODELO = re.compile(r"(?:modelo|impreso|formulario|anexo)[^.;]{0,160}$", re.I)
_A_TRAVES = re.compile(
    r"a trav[eé]s|mediante|por medio|en la sede|en el registro|electr[oó]nic|telem[aá]tic|"
    r"en el siguiente|en la siguiente|en el Punto de Acceso|en la direcci[oó]n|accediendo|aplicaci[oó]n|en la URL",
    re.I,
)
_REGISTROS = re.compile(
    r"art[ií]culos? ?16(?:\.4)?\b(?!\.c)(?=.{0,60}(?:39/2015|procedimiento administrativo|ley))|art\. ?16(?:\.4)?\b", re.I
)
_NO_REGISTROS = re.compile(
    r"excepcional|extranjero|no pueda|incidencia|no se admitir|no ser[aá]n? v[aá]lid|subsan|recursos?\b(?! humanos)|reclamaci|alegaci|"
    r"situaciones distintas",
    re.I,
)
_SOLO_ELECTRONICA = re.compile(
    r"exclusivamente[^.]{0,80}(?:electr[oó]nic|telem[aá]tic|sede)|"
    r"(?:electr[oó]nic|telem[aá]tic)[^.]{0,60}exclusiv|"
    r"obligatoriamente[^.]{0,90}(?:electr[oó]nic|telem[aá]tic)|"
    r"[uú]nicamente (?:por|a trav[eé]s|de forma|mediante)[^.]{0,60}(?:electr[oó]nic|telem[aá]tic|sede)|"
    r"deber[aá]n realizar la presentaci[oó]n de las solicitudes[^.]{0,220}por medios electr[oó]nicos",
    re.I,
)


def _frases(parrafo: str) -> list[str]:
    """Corta en frases sin partir enlaces, abreviaturas ni números de artículo."""
    return re.split(r"(?<!\bSr\.)(?<!\bSra\.)(?<!\bExcmo\.)(?<!\bExcma\.)(?<=[a-záéíóú»)0-9]\.)\s+(?=[A-ZÁÉÍÓÚ¿«])", parrafo)


def _enlaces(texto: str) -> list[tuple[str, int]]:
    salida = []
    for m in _ENLACE.finditer(texto):
        url = m[0].rstrip(_COLA)
        if not url.lower().startswith("http"):
            url = "https://" + url
        try:
            partes = urlsplit(url)
        except ValueError:
            continue
        if not _DOMINIO.fullmatch(partes.hostname or "") or "@" in url:
            continue
        if re.match(r"\s?[\w-]+(?:/[\w.-]+)+", texto[m.end() :]) or re.search(r"https?:// ?$", texto[: m.start()]):
            continue  # el anuncio trae la dirección partida por un espacio: así no lleva a ningún sitio
        if re.search(r"\.(?:pdf|docx?|xlsx?|odt|zip)$", partes.path, re.I):
            continue
        salida.append((url, m.start()))
    return salida


def _opciones(parrafos: list[str]) -> list[str]:
    """Los apartados seguidos de una lista: «a)…», «b)…», «– …»."""
    salida = []
    for p in parrafos:
        if not re.match(r"(?:[a-h]\)|[–•-]|\d\.º)\s", p) or _OTRA_COSA.search(p):
            break
        salida.append(p)
    return salida


def _habla_de_presentar(frase: str) -> bool:
    return bool(_SOLICITUD.search(frase) and _PRESENTAR.search(frase) and not _OTRA_COSA.search(frase))


def _puntos(url: str, antes: str) -> int:
    """Cuánto se parece este enlace al sitio donde se presenta (y no a donde se baja un papel)."""
    casa = urlsplit(url).hostname or ""
    puntos = 0
    if re.match(r"(?:ips|sede|seu|egoitza|seuelectronica|sedeelectronica|eseu|esede|registroelectronico|re[cg])\.", casa) or "sede" in casa:
        puntos += 3
    if "funciona.es" in casa:
        puntos += 3
    if _A_TRAVES.search(antes[-220:]):
        puntos += 2
    if _MODELO.search(antes) and (
        re.search(r"(?:modelo|impreso)[^.;:]{0,60}(?:establecid|disponible|publicad|figura|est[aá])[^.;:]{0,60}:?\s*$", antes)
        or re.search(r"(?:est[aá]|est[eé]n|encuentra) (?:a disposici[oó]n|disponible)|descarga|facilitad", antes)
        or not _A_TRAVES.search(antes[-120:])
    ):
        puntos -= 2
    return puntos


def como(parrafos: list[str]) -> dict:
    """Devuelve lo que el anuncio dice sobre cómo apuntarse. Vacío si no dice nada claro.

    enlace      dirección en la que se presenta la solicitud
    modelo      «790» o «anexo II», si hay que usar uno concreto
    registro    True si también vale cualquier registro público (artículo 16.4 de la Ley 39/2015)
    electronica True si el anuncio dice que solo se admite por internet
    funciona    True si es por el Portal Funciona, que es solo para personal de la Administración
    sede        True si dice que es por la sede electrónica pero no da la dirección
    """
    mejor: tuple[int, int, str] | None = None
    salida: dict = {}
    for i, parrafo in enumerate(parrafos):
        for frase in _frases(parrafo):
            if _SOLICITUD.search(frase) and _REGISTROS.search(frase) and not _NO_REGISTROS.search(frase) or (
                re.match(r"(?:Asimismo,? |Igualmente,? )?(?:también )?podr[aá]n? (?:también )?(?:presentar|remitir|enviar)", frase, re.I)
                and _habla_de_presentar(parrafo.split(frase)[0])
                and _REGISTROS.search(frase)
                and not _NO_REGISTROS.search(frase)
            ):
                salida["registro"] = True
            if not _habla_de_presentar(frase):
                continue
            if _SOLO_ELECTRONICA.search(frase):
                salida["electronica"] = True
            if m := re.search(r"\b79[01]\b", frase):
                salida["modelo"] = m[0]
            elif "modelo" not in salida and (
                m := re.search(r"(?:modelo|impreso|instancia|solicitud)[^.;]{0,90}\banexo ([IVX]{1,5}|\d{1,2})\b", frase, re.I)
            ):
                salida["modelo"] = "anexo " + m[1].upper()
            if re.search(r"portal «?funciona", frase, re.I):
                salida["funciona"] = True
            if re.search(r"(?:a trav[eé]s de|en|por|mediante) (?:la|su) (?:propia )?sede electr[oó]nica", frase, re.I):
                salida["sede"] = True
            candidatos = [(u, frase[:p]) for u, p in _enlaces(frase)]
            if frase.rstrip().endswith(":"):
                # «…se presentarán:» y debajo, «a) en el Registro General…», «b) en la sede electrónica…»
                for opcion in _opciones(parrafos[i + 1 : i + 8]):
                    if _REGISTROS.search(opcion) and not _NO_REGISTROS.search(opcion):
                        salida["registro"] = True
                    candidatos += [(u, frase + " " + opcion[:p]) for u, p in _enlaces(opcion)[:1]]
                if not candidatos and i + 1 < len(parrafos):
                    candidatos = [(u, frase + " " + parrafos[i + 1][:p]) for u, p in _enlaces(parrafos[i + 1])[:1]]
            for url, antes in candidatos:
                puntos = _puntos(url, antes)
                if puntos >= 2 and (mejor is None or puntos > mejor[0]):
                    mejor = (puntos, i, url)
    if mejor:
        salida["enlace"] = mejor[2]
        salida.pop("sede", None)
        if "funciona.es" in (urlsplit(mejor[2]).hostname or ""):
            salida["funciona"] = True
    if salida.get("electronica"):
        salida.pop("registro", None)
    return salida
