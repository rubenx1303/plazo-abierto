"""Días inhábiles y cómputo de plazos (artículo 30 de la Ley 39/2015).

Solo se descuentan los festivos que lo son en toda España. Los autonómicos y
locales alargan el plazo, nunca lo acortan, así que la fecha que sale de aquí es
la más temprana posible: quien se apunte antes de ese día llega a tiempo.
"""

import calendar
import datetime as dt
import json
import re
from pathlib import Path

FICHERO = Path(__file__).resolve().parents[2] / "datos" / "festivos.json"
FESTIVOS: dict[int, set[str]] = {}

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def cargar(fichero: Path = FICHERO) -> None:
    FESTIVOS.clear()
    for anio, datos in json.loads(fichero.read_text(encoding="utf-8")).items():
        FESTIVOS[int(anio)] = set(datos["dias"])


def leer_resolucion(parrafos: list[str]) -> list[str]:
    """Saca los días inhábiles en toda España de la resolución que sale cada otoño."""
    mes, dias = None, []
    for p in (" ".join(p.split()) for p in parrafos):
        cabecera = re.match(r"(\w+): Todos los sábados y domingos", p)
        if cabecera and cabecera[1].lower() in MESES:
            mes = MESES.index(cabecera[1].lower()) + 1
        dia = re.match(r"Día (\d+): Inhábil en todo el territorio nacional", p)
        if mes and dia:
            dias.append(f"{mes:02}-{int(dia[1]):02}")
    return dias


class SinCalendario(Exception):
    """Falta el calendario oficial de ese año."""


def habil(dia: dt.date) -> bool:
    if not FESTIVOS:
        cargar()
    if dia.weekday() >= 5:
        return False
    if dia.year not in FESTIVOS:
        raise SinCalendario(f"Falta el calendario de días inhábiles de {dia.year}")
    return dia.strftime("%m-%d") not in FESTIVOS[dia.year]


def siguiente_habil(dia: dt.date) -> dt.date:
    while not habil(dia):
        dia += dt.timedelta(1)
    return dia


def cierre(publicado: dt.date, cantidad: int, unidad: str) -> dt.date:
    """Último día del plazo. Se empieza a contar al día siguiente de publicarse."""
    if unidad == "hábiles":
        dia = publicado
        while cantidad:
            dia += dt.timedelta(1)
            cantidad -= habil(dia)
        return dia
    if unidad == "naturales":
        return siguiente_habil(publicado + dt.timedelta(cantidad))
    if unidad == "meses":
        # Termina el mismo día del mes en que se publicó o, si no existe, el último.
        meses = publicado.year * 12 + publicado.month - 1 + cantidad
        anio, mes = meses // 12, meses % 12 + 1
        ultimo = calendar.monthrange(anio, mes)[1]
        return siguiente_habil(dt.date(anio, mes, min(publicado.day, ultimo)))
    raise ValueError(unidad)
