"""El archivo de convocatorias: un fichero de texto por año, una convocatoria por línea."""

import datetime as dt
import json
import re
from pathlib import Path

from . import calendario

DATOS = Path(__file__).resolve().parents[2] / "datos"


class Archivo:
    def __init__(self, carpeta: Path = DATOS):
        self.carpeta = carpeta
        self.convocatorias: dict[str, dict] = {}
        for fichero in sorted(carpeta.glob("convocatorias-*.jsonl")):
            for linea in fichero.read_text(encoding="utf-8").splitlines():
                c = json.loads(linea)
                self.convocatorias[c["id"]] = c
        estado = carpeta / "estado.json"
        self.estado = json.loads(estado.read_text(encoding="utf-8")) if estado.exists() else {}

    def guardar(self) -> None:
        por_anio: dict[str, list[dict]] = {}
        for c in self.convocatorias.values():
            por_anio.setdefault(c["fecha"][:4], []).append(c)
        for anio, lista in por_anio.items():
            lista.sort(key=lambda c: (c["fecha"], int(c["id"].rsplit("-", 1)[1])))
            texto = "".join(
                json.dumps(c, ensure_ascii=False, separators=(",", ":")) + "\n" for c in lista
            )
            destino = self.carpeta / f"convocatorias-{anio}.jsonl"
            destino.write_text(texto, encoding="utf-8", newline="\n")
        (self.carpeta / "estado.json").write_text(
            json.dumps(self.estado, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8",
            newline="\n",
        )

    def anotar(self, anuncio: dict) -> bool:
        """Añade una convocatoria nueva. Si ya estaba, actualiza lo leído y respeta los cambios."""
        previa = self.convocatorias.get(anuncio["id"], {})
        cambios = previa.get("cambios")
        if cambios:
            anuncio = anuncio | {"cambios": cambios}
        self.convocatorias[anuncio["id"]] = anuncio
        return not previa

    def originales(self, cambio: dict) -> list[str]:
        """Convocatorias a las que se refiere una corrección, retirada o ampliación."""
        if cambio["cambia"]:
            conocidas = [i for i in cambio["cambia"] if i in self.convocatorias]
            # El BOE a veces enlaza un anuncio vecino por error: tiene que ser el mismo organismo.
            if organismo := cambio.get("organismo"):
                mismas = [
                    i for i in conocidas if self.convocatorias[i]["organismo"] == organismo
                ]
                return mismas or (conocidas if len(cambio["cambia"]) == 1 else [])
            return conocidas
        # Sin enlace: se busca la convocatoria cuyo título repite el cambio.
        cola = re.split(r"por (?:la|el) que ", cambio["titulo"], maxsplit=2)
        if len(cola) < 3 or len(cola[2]) < 60:
            return []
        iguales = [
            c["id"]
            for c in self.convocatorias.values()
            if c["ambito"] != "local"
            and c["fecha"] <= cambio["fecha"]
            and c["titulo"].endswith(cola[2])
        ]
        return iguales if len(iguales) == 1 else []

    def aplicar(self, cambio: dict) -> list[str]:
        tocadas = self.originales(cambio)
        for i in tocadas:
            nota = {k: cambio[k] for k in ("id", "fecha", "que", "plazo", "parcial") if k in cambio}
            if corregido := cambio.get("corregido", {}).get(i):
                nota["corregido"] = corregido
            cambios = self.convocatorias[i].setdefault("cambios", [])
            cambios[:] = [c for c in cambios if c["id"] != nota["id"]] + [nota]
            cambios.sort(key=lambda c: (c["fecha"], c["id"]))
        return tocadas


def vigente(c: dict) -> dict:
    """La convocatoria con las correcciones del BOE ya aplicadas («donde dice… debe decir…»)."""
    for cambio in c.get("cambios", []):
        c = c | cambio.get("corregido", {})
    return c


def _nuevo_cierre(cambio: dict, cierre: str | None) -> str | None:
    """El cierre que fija un cambio: una fecha propia o unos días que se suman al que había."""
    plazo = cambio.get("plazo", {})
    if "mas" in plazo and cierre:
        try:
            return calendario.cierre(dt.date.fromisoformat(cierre), *plazo["mas"]).isoformat()
        except calendario.SinCalendario:
            return None
    return plazo.get("cierre")


def situacion(c: dict, hoy: dt.date) -> dict:
    """Cómo queda el plazo de la convocatoria después de todos sus cambios."""
    c = vigente(c)
    plazo = c["plazo"]
    varias = len(c["puestos"]) > 1 or any(p.get("n") != 1 for p in c["puestos"])
    s = {
        "cierre": plazo.get("cierre"),
        "abre": plazo.get("abre"),
        "seguro": bool(plazo.get("seguro")),
        "motivo": plazo.get("motivo"),
        "retirada": False,
        "vista": c["fecha"],  # desde cuándo se enseña si no se sabe cuándo cierra
        "avisos": [],
    }
    for cambio in c.get("cambios", []):
        que, aviso = cambio["que"], {"id": cambio["id"], "fecha": cambio["fecha"]}
        if que == "retira":
            s["retirada"] = True
        elif que == "toca el plazo" or not (nuevo := _nuevo_cierre(cambio, s["cierre"])):
            if que in ("toca el plazo", "abre plazo"):
                s["seguro"], s["motivo"] = False, "un cambio posterior toca el plazo"
                if s["cierre"] and s["cierre"] < hoy.isoformat():
                    # La fecha de antes ya no vale y la nueva no se sabe.
                    s["cierre"], s["vista"] = None, cambio["fecha"]
        else:
            parcial = cambio.get("parcial") == "algunas" or (cambio.get("parcial") and len(c["puestos"]) > 1)
            if parcial and s["cierre"] and hoy.isoformat() <= s["cierre"] < nuevo:
                # No se sabe a qué plazas alcanza: vale la primera fecha, que es la prudente.
                s["seguro"], s["motivo"] = False, "ampliado solo para algunas"
            elif parcial and (not s["cierre"] or nuevo > s["cierre"]):
                s |= {"cierre": nuevo, "seguro": False, "motivo": "reabierto solo para algunas"}
            elif not s["cierre"] or nuevo > s["cierre"]:
                s["cierre"] = nuevo
                if "mas" not in cambio["plazo"]:
                    s |= {"seguro": bool(cambio["plazo"].get("seguro")), "motivo": cambio["plazo"].get("motivo")}
            aviso["parcial"] = bool(cambio.get("parcial")) and varias
        s["avisos"].append(aviso | {"que": que})
    return s
