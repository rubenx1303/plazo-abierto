"""Convierte la página de un anuncio del BOE en datos sueltos: título, fecha, párrafos y notas."""

import datetime as dt
import re
from html.parser import HTMLParser

from .calendario import MESES


class PaginaRara(ValueError):
    """La página no tiene la forma de siempre."""


def _limpio(texto: str) -> str:
    return " ".join(texto.split())


class _Lector(HTMLParser):
    """Guarda (zona, etiqueta, texto, primer enlace) de cada bloque que interesa."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.zona = "cabecera"
        self.bloques: list[tuple[str, str, str, str]] = []
        self.abierto: tuple[str, str] | None = None
        self.trozos: list[str] = []
        self.enlace = ""

    def handle_starttag(self, etiqueta, atributos):
        atributos = dict(atributos)
        if etiqueta == "div" and atributos.get("id") in ("textoxslt", "analisis"):
            self.zona = atributos["id"]
        elif etiqueta == "a" and self.abierto and not self.enlace:
            self.enlace = atributos.get("href") or ""
        elif re.fullmatch(r"p|li|h\d|dt|dd", etiqueta):
            self._cerrar()
            if atributos.get("class") == "linkSubir":  # aquí termina el anuncio
                self.zona = "pie"
            self.abierto = (self.zona, etiqueta)

    def handle_endtag(self, etiqueta):
        if self.abierto and etiqueta == self.abierto[1]:
            self._cerrar()

    def handle_comment(self, texto):
        if "#textoxslt" in texto:
            self._cerrar()
            self.zona = "entre"

    def handle_data(self, texto):
        if self.abierto:
            self.trozos.append(texto)

    def _cerrar(self):
        if self.abierto:
            self.bloques.append((*self.abierto, _limpio("".join(self.trozos)), self.enlace))
        self.abierto, self.trozos, self.enlace = None, [], ""


def leer(html: str) -> dict:
    lector = _Lector()
    lector.feed(html)
    lector.close()
    cabecera = [(e, t) for zona, e, t, _ in lector.bloques if zona == "cabecera"]
    campos = {t: cabecera[i + 1][1] for i, (e, t) in enumerate(cabecera[:-1]) if e == "dt"}
    titulo = next((t for e, t in cabecera if e == "h3"), "")
    fecha = re.search(r", de (\d+) de (\w+) de (\d{4})", campos.get("Publicado en:", ""))
    if not titulo or not fecha or "Referencia:" not in campos:
        raise PaginaRara(titulo or html[:200])

    notas, anteriores, apartado = [], [], "ANÁLISIS"
    for zona, etiqueta, texto, enlace in lector.bloques:
        if zona != "analisis":
            continue
        if etiqueta[0] == "h":
            apartado = texto
        elif etiqueta == "li" and apartado == "ANÁLISIS":
            if not re.match(r"Rango:|Fecha de |Entrada en vigor|Permalink", texto):
                notas.append(texto)
        elif etiqueta == "li" and apartado == "Referencias anteriores":
            citado = re.search(r"BOE-[A-Z]-\d{4}-\d+", enlace)
            verbo = re.match(r"(?:[A-ZÁÉÍÓÚÑ]+\b,? ?)+", texto)
            anteriores.append(
                {"a": citado[0] if citado else None, "que": verbo[0].strip() if verbo else ""}
            )
    return {
        "id": campos["Referencia:"],
        "departamento": campos.get("Departamento:", ""),
        "fecha": dt.date(int(fecha[3]), MESES.index(fecha[2]) + 1, int(fecha[1])),
        "titulo": titulo,
        "notas": notas,
        "anteriores": anteriores,
        "parrafos": [t for zona, e, t, _ in lector.bloques if zona == "textoxslt" and t],
    }
