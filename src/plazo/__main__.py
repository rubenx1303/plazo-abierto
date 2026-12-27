"""python -m plazo: lee los BOE que falten, los guarda y prepara la web.

Está pensado para lanzarse solo cada mañana. Se puede repetir sin miedo: el
resultado es el mismo y, si algo no cuadra, se detiene sin publicar nada.
"""

import argparse
import datetime as dt
import json
import sys
from zoneinfo import ZoneInfo

from . import boe, calendario, lectura, salida
from .archivo import Archivo


class NoCuadra(Exception):
    """Algo ha cambiado en el BOE o en la lectura; mejor no publicar."""


def aprender_calendario(resumen: dict) -> None:
    """El calendario de días inhábiles del año siguiente también se lee del BOE."""
    hallado = boe.calendario_inhabiles(resumen)
    if not hallado:
        return
    anio, identificador = hallado
    guardado = json.loads(calendario.FICHERO.read_text(encoding="utf-8"))
    if str(anio) in guardado:
        return
    dias = calendario.leer_resolucion(boe.anuncios([identificador])[identificador]["parrafos"])
    if not 6 <= len(dias) <= 12:
        print(f"::warning::El calendario de {anio} ({identificador}) no se entiende: {dias}")
        return
    guardado[str(anio)] = {"boe": identificador, "dias": dias}
    texto = json.dumps(guardado, ensure_ascii=False, indent=1) + "\n"
    calendario.FICHERO.write_text(texto, encoding="utf-8", newline="\n")
    calendario.cargar()
    print(f"Aprendido el calendario de {anio}: {', '.join(dias)}")


def leer_dias(archivo: Archivo, desde: dt.date, hasta: dt.date, releer: bool = False) -> int:
    nuevas, cambios, vistos = 0, [], 0
    # Anuncios que no son convocatorias (listas de aprobados, etc.): basta con leerlos una vez.
    otros = {} if releer else dict(archivo.estado.get("otros", {}))
    dias = [desde + dt.timedelta(n) for n in range((hasta - desde).days + 1)]
    for dia in dias:
        resumen = boe.sumario(dia)
        if resumen is None:
            continue
        aprender_calendario(resumen)
        lista = boe.oposiciones(resumen)
        # Lo ya leído no se vuelve a pedir, salvo que le faltara el resumen de plazas,
        # que el BOE añade unos días después.
        pedir = {
            i: (d, e)
            for i, d, e in lista
            if releer
            or (i not in archivo.convocatorias and i not in otros)
            or (i in archivo.convocatorias and falta_resumen(archivo.convocatorias[i]))
        }
        vistos += len(lista)
        for i, pagina in boe.anuncios(list(pedir)).items():
            anuncio = lectura.leer(pagina, *pedir[i])
            if not anuncio or "cambia" in anuncio:
                otros[i] = dia.isoformat()
            if not anuncio:
                continue
            if "cambia" in anuncio:
                cambios.append(anuncio)
            else:
                nuevas += archivo.anotar(anuncio)
        archivo.estado["ultimo"] = max(archivo.estado.get("ultimo", ""), dia.isoformat())
    limite = (hasta - dt.timedelta(15)).isoformat()
    archivo.estado["otros"] = {i: d for i, d in sorted(otros.items()) if d >= limite}
    traer_originales(archivo, cambios)
    for cambio in cambios:
        if pares := cambio.get("sustituye"):
            cambio["corregido"] = {}
            for original, pagina in boe.anuncios(archivo.originales(cambio)).items():
                corregido = lectura.diferencias(pagina, pares, pagina["departamento"].upper())
                if corregido:
                    cambio["corregido"][original] = corregido
                    print(f"  {original} corregida por {cambio['id']}: {', '.join(corregido)}")
        archivo.aplicar(cambio)
    print(f"{desde} a {hasta}: {vistos} anuncios, {nuevas} convocatorias nuevas, {len(cambios)} cambios")
    return nuevas


def falta_resumen(c: dict) -> bool:
    return c["ambito"] != "local" and any("n" not in p for p in c["puestos"])


def traer_originales(archivo: Archivo, cambios: list[dict]) -> None:
    """Un cambio reabre a veces una convocatoria que se publicó antes de empezar este archivo."""
    faltan = [
        i
        for c in cambios
        if c["que"] == "abre plazo"
        for i in c["cambia"]
        if i not in archivo.convocatorias
    ]
    for pagina in boe.anuncios(list(dict.fromkeys(faltan))).values():
        anuncio = lectura.leer(pagina, pagina["departamento"].upper(), "")
        if anuncio and "cambia" not in anuncio:
            archivo.anotar(anuncio)


def comprobar(archivo: Archivo) -> None:
    """Si el BOE cambia de formato, esto salta antes de publicar datos malos."""
    ultimas = sorted(archivo.convocatorias.values(), key=lambda c: (c["fecha"], c["id"]))[-400:]
    if len(ultimas) < 100:
        raise NoCuadra("Hay menos de cien convocatorias guardadas")
    locales = [c for c in ultimas if c["ambito"] == "local"]
    medidas = {
        "anuncios de ayuntamientos sin puestos": sum(not c["puestos"] for c in locales)
        / max(1, len(locales)),
        "anuncios de ayuntamientos sin provincia": sum(not c["provincia"] for c in locales)
        / max(1, len(locales)),
        "convocatorias sin plazo": sum("cierre" not in c["plazo"] for c in ultimas) / len(ultimas),
    }
    for nombre, parte in medidas.items():
        print(f"  {nombre}: {parte:.1%}")
        if parte > 0.15:
            raise NoCuadra(f"Demasiados {nombre}: {parte:.0%}")


def main() -> int:
    opciones = argparse.ArgumentParser(prog="plazo", description=__doc__)
    opciones.add_argument("--desde", type=dt.date.fromisoformat, help="releer desde ese día")
    opciones.add_argument("--hasta", type=dt.date.fromisoformat, help="hasta ese día")
    opciones.add_argument("--releer", action="store_true", help="volver a leer lo ya guardado")
    opciones.add_argument("--sin-boe", action="store_true", help="solo preparar la web")
    o = opciones.parse_args()

    hoy = dt.datetime.now(ZoneInfo("Europe/Madrid")).date()
    archivo = Archivo()
    if not o.sin_boe:
        ultimo = archivo.estado.get("ultimo")
        # Se repasan los últimos diez días: hay suplementos y resúmenes que llegan tarde.
        desde = o.desde or (
            dt.date.fromisoformat(ultimo) - dt.timedelta(10) if ultimo else hoy - dt.timedelta(60)
        )
        leer_dias(archivo, desde, o.hasta or hoy, o.releer)
    try:
        comprobar(archivo)
    except NoCuadra as error:
        print(f"No se publica nada: {error}", file=sys.stderr)
        return 1
    if not o.sin_boe:
        archivo.guardar()
    salida.preparar(archivo, hoy)
    return 0


if __name__ == "__main__":
    sys.exit(main())
