"""Acceso al BOE: el sumario de cada día (datos abiertos) y la página de cada anuncio.

Se respeta su robots.txt: los anuncios que el BOE pide no rastrear no se leen ni se guardan.
"""

import datetime as dt
import functools
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import pagina

SUMARIO = "https://www.boe.es/datosabiertos/api/boe/sumario/{:%Y%m%d}"
ANUNCIO = "https://www.boe.es/diario_boe/txt.php?id={}"
ROBOTS = "https://www.boe.es/robots.txt"
CABECERAS = {"User-Agent": "plazo-abierto (lector de datos abiertos del BOE)"}
# Carpeta opcional donde guardar lo descargado, para no pedirlo dos veces.
CACHE = os.environ.get("PLAZO_CACHE")
PAUSA = 0.2  # segundos entre peticiones
_turno, _siguiente = threading.Lock(), 0.0


def _esperar_turno() -> None:
    global _siguiente
    with _turno:
        momento = max(time.monotonic(), _siguiente)
        _siguiente = momento + PAUSA
    time.sleep(max(0.0, momento - time.monotonic()))


def pedir(url: str, guardar: str | None = None, **cabeceras: str) -> bytes | None:
    """Contenido de la dirección, o None si no existe (domingos, días sin BOE)."""
    copia = Path(CACHE) / guardar if CACHE and guardar else None
    if copia and copia.exists() and copia.stat().st_size:
        return copia.read_bytes()
    for intento in range(5):
        _esperar_turno()
        try:
            peticion = urllib.request.Request(url, headers=CABECERAS | cabeceras)
            with urllib.request.urlopen(peticion, timeout=40) as respuesta:
                contenido = respuesta.read()
            if copia:
                copia.parent.mkdir(parents=True, exist_ok=True)
                copia.write_bytes(contenido)
            return contenido
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            fallo = error
        except OSError as error:
            fallo = error
        time.sleep(2**intento)
    raise ConnectionError(f"El BOE no responde: {url}") from fallo


def _lista(valor) -> list:
    return valor if isinstance(valor, list) else [valor] if valor else []


def sumario(dia: dt.date) -> dict | None:
    crudo = pedir(SUMARIO.format(dia), f"sum/{dia:%Y%m%d}.json", Accept="application/json")
    return json.loads(crudo)["data"]["sumario"] if crudo else None


def oposiciones(resumen: dict) -> list[tuple[str, str, str]]:
    """(identificador, departamento, epígrafe) de la sección II.B, «Oposiciones y concursos».

    Algunos días el BOE mete un nivel de más («texto») entre el departamento y sus anuncios, así
    que se baja por donde haga falta en vez de dar por hecha la forma.
    """
    salida = []

    def bajar(nodo, departamento: str, epigrafe: str) -> None:
        if isinstance(nodo, list):
            for hijo in nodo:
                bajar(hijo, departamento, epigrafe)
        elif isinstance(nodo, dict):
            if "identificador" in nodo:
                salida.append((nodo["identificador"], departamento, epigrafe))
                return
            for clave, hijo in nodo.items():
                for h in _lista(hijo):
                    nombre = h.get("nombre", "") if isinstance(h, dict) else ""
                    bajar(
                        h,
                        nombre if clave == "departamento" else departamento,
                        nombre if clave == "epigrafe" else epigrafe,
                    )

    for diario in _lista(resumen["diario"]):
        for seccion in _lista(diario["seccion"]):
            if seccion["codigo"] == "2B":
                bajar(seccion, "", "")
    return salida


def calendario_inhabiles(resumen: dict) -> tuple[int, str] | None:
    """Si ese día sale el calendario oficial de días inhábiles: (año, identificador)."""
    texto = json.dumps(resumen, ensure_ascii=False)
    if "calendario de días inhábiles en el ámbito de la Administración General" not in texto:
        return None

    def buscar(nodo):
        if isinstance(nodo, dict):
            titulo = nodo.get("titulo", "")
            if "calendario de días inhábiles en el ámbito de la Administración General" in titulo:
                if titulo.rstrip(".")[-4:].isdigit() and "corrig" not in titulo:
                    return int(titulo.rstrip(".")[-4:]), nodo["identificador"]
            nodo = list(nodo.values())
        if isinstance(nodo, list):
            for hijo in nodo:
                if hallado := buscar(hijo):
                    return hallado
        return None

    return buscar(resumen)


@functools.cache
def excluidos() -> frozenset[str]:
    """Anuncios que el BOE pide no rastrear."""
    robots = pedir(ROBOTS) or b""
    return frozenset(re.findall(r"BOE-[A-Z]-\d{4}-\d+", robots.decode("utf-8")))


def anuncios(identificadores: list[str]) -> dict[str, dict]:
    """Lo que dice cada anuncio, ya separado en título, párrafos y notas."""
    permitidos = [i for i in identificadores if i not in excluidos()]
    with ThreadPoolExecutor(4) as grupo:
        paginas = grupo.map(lambda i: pedir(ANUNCIO.format(i), f"html/{i}.html"), permitidos)
        return {
            i: pagina.leer(p.decode("utf-8")) for i, p in zip(permitidos, paginas, strict=True) if p
        }
