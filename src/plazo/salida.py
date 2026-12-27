"""Lo que usa la web: la lista de lo abierto, los calendarios y la descarga del año."""

import csv
import datetime as dt
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from . import lugares, sedes
from .archivo import Archivo, situacion, vigente
from .lectura import ESTUDIOS_GRUPO

WEB = Path(__file__).resolve().parents[2] / "web"
FICHA = "https://www.boe.es/diario_boe/txt.php?id={}"
SIN_FECHA = 45  # días que se enseña una convocatoria cuyo cierre no se sabe
ESTUDIOS = {
    "nada": "Sin título",
    "eso": "ESO",
    "bach": "Bachillerato o FP de grado medio",
    "fps": "FP de grado superior",
    "uni": "Universidad",
}
ACCESOS = {
    "libre": "libre",
    "discapacidad": "reservado a personas con discapacidad",
    "interna": "promoción interna",
    "movilidad": "movilidad entre administraciones",
    "concurso": "concurso entre funcionarios",
    "designación": "libre designación entre funcionarios",
    "docente": "profesorado universitario",
    "reservada": "plazas reservadas a un colectivo",
}


def estudios(puesto: dict) -> str | None:
    return puesto.get("estudios") or ESTUDIOS_GRUPO.get(puesto.get("grupo", ""))


def abierta(c: dict, s: dict, hoy: dt.date) -> bool:
    if s["retirada"]:
        return False
    if s["cierre"]:
        return s["cierre"] >= hoy.isoformat()
    return (hoy - dt.date.fromisoformat(s["vista"])).days <= SIN_FECHA


def sedes_vistas(archivo: Archivo) -> dict[str, str]:
    """La sede que da cada universidad u organismo en sus anuncios, para cuando en uno se la calla."""
    vistas: dict[str, Counter] = {}
    for c in archivo.convocatorias.values():
        casa = urlsplit(c.get("como", {}).get("enlace", "")).hostname or ""
        if re.match(r"(?:sede|seu|egoitza)\w*\.", casa) and c["ambito"] != "local":
            vistas.setdefault(c["organismo"], Counter())[casa] += 1
    return {
        o: f"https://{casa}/"
        for o, cuenta in vistas.items()
        for casa, n in cuenta.most_common(1)
        if n >= 2 and n > sum(cuenta.values()) / 2
    }


def donde(c: dict, vistas: dict[str, str]) -> dict:
    """Dónde y cómo apuntarse, con las claves cortas que usa la web."""
    salida = {}
    if b := c.get("bases"):
        salida["b"] = b | ({"u": u} if (u := sedes.boletin(b["boletin"])) else {})
    if c["ambito"] == "local":
        if s := sedes.de(c["organismo"], c.get("provincia")):
            salida["s"] = s
    elif h := c.get("como"):
        cortas = {
            "enlace": "u", "modelo": "m", "registro": "r", "electronica": "i", "funciona": "fu", "sede": "se",
        }  # fmt: skip
        salida["h"] = {cortas[k]: 1 if v is True else v for k, v in h.items()}
        if "fu" in salida["h"]:
            salida["h"].pop("u", None)  # solo se abre desde la red de la Administración
        if not {"u", "fu"} & set(salida["h"]) and ("se" in salida["h"] or "i" in salida["h"]) and c["organismo"] in vistas:
            salida["h"]["v"] = vistas[c["organismo"]]
    return salida


def enlace_para_apuntarse(fila: dict) -> str:
    h = fila.get("h", {})
    return h.get("u") or h.get("v") or fila.get("s", {}).get("u", "")


def filas(archivo: Archivo, hoy: dt.date) -> list[dict]:
    salida = []
    vistas = sedes_vistas(archivo)
    for c in archivo.convocatorias.values():
        s = situacion(c, hoy)
        c = vigente(c)
        if not abierta(c, s, hoy):
            continue
        fila = {
            "id": c["id"],
            "f": c["fecha"],
            "o": c["organismo"],
            "a": c["ambito"],
            "c": s["cierre"],
            "t": c["plazo"].get("texto"),
        }
        if c.get("provincia"):
            fila["p"] = c["provincia"]
        if s["abre"]:
            fila["ab"] = s["abre"]
        if not s["seguro"]:
            fila["m"] = s["motivo"]
        if c["plazo"].get("desde"):
            fila["d"] = c["plazo"]["desde"]
        fila |= donde(c, vistas)
        if s["avisos"]:
            fila["av"] = s["avisos"]
        fila["q"] = [
            {k: v for k, v in {
                "n": p.get("n"), "x": p["puesto"], "g": p.get("grupo"), "e": estudios(p),
                "de": p.get("deducido"), "l": p.get("laboral"), "s": p.get("sistema"),
                "ac": p["acceso"],
            }.items() if v is not None}
            for p in c["puestos"]
        ]  # fmt: skip
        salida.append(fila)
    salida.sort(key=lambda f: (f["c"] or "9999", f["f"], f["id"]))
    return salida


# ------------------------------------------------------------------ calendarios


def ficha(nombre: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", lugares.llano(nombre)).strip("-")


def _escapar(texto: str) -> str:
    return re.sub(r"([\\;,])", r"\\\1", texto).replace("\n", "\\n")


def _doblar(linea: str) -> str:
    """Las líneas de un calendario no pasan de 75 bytes (RFC 5545)."""
    trozos, actual = [], ""
    for letra in linea:
        if len((actual + letra).encode()) > (75 if not trozos else 74):
            trozos.append(actual)
            actual = ""
        actual += letra
    return "\r\n ".join([*trozos, actual])


def calendario(nombre: str, eventos: list[tuple[dict, list[dict]]], ahora: str) -> str:
    lineas = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Plazo abierto//ES", "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH", f"X-WR-CALNAME:{_escapar(nombre)}", "X-WR-TIMEZONE:Europe/Madrid",
        "REFRESH-INTERVAL;VALUE=DURATION:PT12H", "X-PUBLISHED-TTL:PT12H",
    ]  # fmt: skip
    for f, puestos in eventos:
        dia = dt.date.fromisoformat(f["c"])
        primero = puestos[0]["x"] + (f" y {len(puestos) - 1} más" if len(puestos) > 1 else "")
        donde = f["o"] + (f" ({f['p']})" if f.get("p") and f["p"] not in f["o"] else "")
        detalle = [f"{p['n']} de {p['x']}" if p.get("n") else p["x"] for p in puestos]
        if f.get("m"):
            detalle.append("La fecha es la más temprana posible: compruébala en el anuncio.")
        else:
            detalle.append("Con festivos autonómicos o locales puede cerrar algún día después.")
        if ir := enlace_para_apuntarse(f):
            detalle.append(f"Dónde apuntarse: {ir}")
        detalle.append("Anuncio: " + FICHA.format(f["id"]))
        lineas += [
            "BEGIN:VEVENT",
            f"UID:{f['id']}@plazo-abierto",
            f"DTSTAMP:{ahora}",
            f"DTSTART;VALUE=DATE:{dia:%Y%m%d}",
            f"DTEND;VALUE=DATE:{dia + dt.timedelta(1):%Y%m%d}",
            f"SUMMARY:{_escapar(f'Cierra: {primero}, {donde}')}",
            f"DESCRIPTION:{_escapar(chr(10).join(detalle))}",
            f"URL:{FICHA.format(f['id'])}",
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ]
    lineas.append("END:VCALENDAR")
    return "\r\n".join(_doblar(x) for x in lineas) + "\r\n"


def _para_todos(puesto: dict) -> bool:
    return bool({"libre", "discapacidad"} & set(puesto["ac"]))


def calendarios(lista: list[dict], destino: Path, ahora: str) -> int:
    destino.mkdir(parents=True, exist_ok=True)
    for viejo in destino.glob("*.ics"):
        viejo.unlink()
    lugares_ = {"todo": None, "estado": "estado"} | {ficha(p): p for p in lugares.PROVINCIAS}
    for clave, lugar in lugares_.items():
        for nivel in (None, *ESTUDIOS):
            eventos = []
            for f in lista:
                if not f["c"]:
                    continue
                if lugar == "estado" and f["a"] != "estado":
                    continue
                if lugar not in (None, "estado") and f.get("p") != lugar:
                    continue
                puestos = [
                    p for p in f["q"] if _para_todos(p) and (not nivel or p.get("e") == nivel)
                ]
                if puestos:
                    eventos.append((f, puestos))
            nombre = "Oposiciones" + (
                " del Estado" if lugar == "estado" else f" en {lugar}" if lugar else ""
            )
            nombre += f", {ESTUDIOS[nivel]}" if nivel else ""
            fichero = destino / f"{clave}{'-' + nivel if nivel else ''}.ics"
            fichero.write_text(calendario(nombre, eventos, ahora), encoding="utf-8", newline="")
    return len(lugares_) * (len(ESTUDIOS) + 1)


# --------------------------------------------------------------------- descarga

COLUMNAS = [
    "anuncio", "publicado", "organismo", "ambito", "provincia", "plazas", "puesto", "acceso",
    "grupo", "estudios", "sistema", "personal_laboral", "plazo", "cierre", "fecha_segura",
    "retirada", "donde_apuntarse", "bases", "enlace",
]  # fmt: skip


def tabla(archivo: Archivo, anio: str, destino: Path, hoy: dt.date) -> int:
    n = 0
    vistas = sedes_vistas(archivo)
    with destino.open("w", encoding="utf-8-sig", newline="") as f:
        escribir = csv.writer(f, delimiter=";")
        escribir.writerow(COLUMNAS)
        for c in sorted(archivo.convocatorias.values(), key=lambda c: (c["fecha"], c["id"])):
            if not c["fecha"].startswith(anio):
                continue
            s = situacion(c, hoy)
            c = vigente(c)
            ir = donde(c, vistas)
            b = ir.get("b", {})
            bases = b and f"{b['boletin']}{' n.º ' + b['numero'] if 'numero' in b else ''}, {b['fecha']}"
            for p in c["puestos"]:
                n += 1
                escribir.writerow([
                    c["id"], c["fecha"], c["organismo"], c["ambito"], c.get("provincia") or "",
                    p.get("n", ""), p["puesto"], " y ".join(ACCESOS[a] for a in p["acceso"]),
                    p.get("grupo", ""), ESTUDIOS.get(estudios(p), ""), p.get("sistema", ""),
                    "sí" if p.get("laboral") else "", c["plazo"].get("texto", ""),
                    s["cierre"] or "", "sí" if s["seguro"] else "no",
                    "sí" if s["retirada"] else "", enlace_para_apuntarse(ir), bases or "", FICHA.format(c["id"]),
                ])  # fmt: skip
    return n


def preparar(archivo: Archivo, hoy: dt.date, web: Path = WEB) -> None:
    datos = web / "datos"
    datos.mkdir(parents=True, exist_ok=True)
    lista = filas(archivo, hoy)
    ultimo = archivo.estado["ultimo"]
    anio = ultimo[:4]
    tabla(archivo, anio, datos / f"oposiciones-{anio}.csv", hoy)
    ahora = f"{ultimo.replace('-', '')}T080000Z"
    n = calendarios(lista, web / "calendario", ahora)
    festivos = Path(__file__).resolve().parents[2] / "datos" / "festivos.json"
    paquete = {
        "ultimo": ultimo,
        "anio": anio,
        "convocatorias": sum(c["fecha"].startswith(anio) for c in archivo.convocatorias.values()),
        "festivos": {
            a: d["dias"] for a, d in json.loads(festivos.read_text(encoding="utf-8")).items()
        },
        "filas": lista,
    }
    (datos / "abiertas.json").write_text(
        json.dumps(paquete, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    print(f"{len(lista)} convocatorias abiertas, {n} calendarios")
