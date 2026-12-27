"""A qué página ir para apuntarse a lo que convoca un ayuntamiento, una diputación o un cabildo.

El BOE no lo dice: solo cita el boletín que publica las bases. `datos/sedes.json` guarda la sede
electrónica de cada uno (o, si no se encontró, su web) y la página de cada boletín. Solo entran
direcciones que respondían y que eran de quien decían ser; las demás se dejan fuera.
"""

import json
import re
from functools import cache
from pathlib import Path

from . import lugares

FICHERO = Path(__file__).resolve().parents[2] / "datos" / "sedes.json"
_ARTICULO = re.compile(r"^(.+), (el|la|los|las|l'|els|les|o|a|os|as)$")
_MUNICIPIO = re.compile(r"^(?:Ayuntamiento|Ajuntament|Concello|Concejo) (de la Villa de |de |del |d')(.+)$")


def _junto(texto: str) -> str:
    return re.sub(r"[^a-z0-9]", "", lugares.llano(texto))


def _formas(nombre: str) -> set[str]:
    """«Alcoi/Alcoy», «Coruña, A» o «Vall d'Uixó, la»: todas las maneras de escribirlo."""
    formas = set()
    for trozo in [nombre, *re.split(r"\s*/\s*|\s+-\s+", nombre)]:
        trozo = re.sub(r"\(.*?\)", "", trozo).strip()
        if m := _ARTICULO.match(trozo):
            trozo = m[2] + " " + m[1]
        if junto := _junto(trozo):
            formas.add(junto)
    return formas


@cache
def _tablas() -> tuple[dict, dict, dict]:
    datos = json.loads(FICHERO.read_text(encoding="utf-8"))
    municipios: dict[tuple[str, str], list[dict]] = {}
    for m in datos["municipios"]:
        for forma in {f for n in m["n"] for f in _formas(n)}:
            municipios.setdefault((m["p"], forma), []).append(m)
    entidades = {_junto(n): e for e in datos["entidades"] for n in e["n"]}
    boletines = {_junto(n): b for b in datos["boletines"] for n in b["n"]}
    return municipios, entidades, boletines


def _municipio(nombre: str, provincia: str | None) -> dict | None:
    municipios = _tablas()[0]
    exactos = municipios.get((provincia or "", _junto(nombre)), [])
    if len(exactos) == 1:
        return exactos[0]
    hallados = {id(m): m for f in _formas(nombre) for m in municipios.get((provincia or "", f), [])}
    return next(iter(hallados.values())) if len(hallados) == 1 else None


def de(organismo: str, provincia: str | None) -> dict | None:
    """{«u»: dirección, «k»: «sede» o «web», «de»: de quién es si no es del propio organismo}."""
    principal, _, resto = organismo.partition(", ")
    hallado = None
    if m := _MUNICIPIO.match(organismo):
        # «Castell d'Aro, Platja d'Aro i s'Agaró» lleva comas en el nombre: primero, entero.
        hallado = _municipio(m[2], provincia)
        if hallado:
            principal, resto = organismo, ""
        elif resto:
            hallado = _municipio(_MUNICIPIO.match(principal)[2], provincia)
        if not hallado and m[1] == "del ":
            hallado = _municipio("El " + m[2].partition(", ")[0], provincia)
    else:
        entidades = _tablas()[1]
        hallado = entidades.get(_junto(organismo))
        if hallado:
            resto = ""
        elif resto:
            hallado = entidades.get(_junto(principal))
        elif m := re.search(r" del (Ayuntamiento de .+)$", organismo):
            # «Gerencia Municipal de Urbanismo del Ayuntamiento de…»
            hallado, principal, resto = _municipio(_MUNICIPIO.match(m[1])[2], provincia), m[1], "sí"
    if not hallado or not (hallado.get("s") or hallado.get("w")):
        return None
    salida = {"u": hallado.get("s") or hallado["w"], "k": "sede" if hallado.get("s") else "web"}
    if resto:  # un patronato o un instituto: la sede es la de quien lo creó
        salida["de"] = principal
    return salida


def boletin(nombre: str) -> str | None:
    hallado = _tablas()[2].get(_junto(nombre))
    return hallado["u"] if hallado else None
