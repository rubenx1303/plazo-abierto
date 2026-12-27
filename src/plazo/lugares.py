"""De los nombres que usa el BOE a la provincia."""

import re
import unicodedata

PROVINCIAS = {
    "A Coruña": "Galicia", "Álava": "País Vasco", "Albacete": "Castilla-La Mancha",
    "Alicante": "Comunitat Valenciana", "Almería": "Andalucía", "Asturias": "Asturias",
    "Ávila": "Castilla y León", "Badajoz": "Extremadura", "Barcelona": "Cataluña",
    "Bizkaia": "País Vasco", "Burgos": "Castilla y León", "Cáceres": "Extremadura",
    "Cádiz": "Andalucía", "Cantabria": "Cantabria", "Castellón": "Comunitat Valenciana",
    "Ceuta": "Ceuta", "Ciudad Real": "Castilla-La Mancha", "Córdoba": "Andalucía",
    "Cuenca": "Castilla-La Mancha", "Gipuzkoa": "País Vasco", "Girona": "Cataluña",
    "Granada": "Andalucía", "Guadalajara": "Castilla-La Mancha", "Huelva": "Andalucía",
    "Huesca": "Aragón", "Illes Balears": "Illes Balears", "Jaén": "Andalucía",
    "La Rioja": "La Rioja", "Las Palmas": "Canarias", "León": "Castilla y León",
    "Lleida": "Cataluña", "Lugo": "Galicia", "Madrid": "Madrid", "Málaga": "Andalucía",
    "Melilla": "Melilla", "Murcia": "Murcia", "Navarra": "Navarra", "Ourense": "Galicia",
    "Palencia": "Castilla y León", "Pontevedra": "Galicia", "Salamanca": "Castilla y León",
    "Santa Cruz de Tenerife": "Canarias", "Segovia": "Castilla y León",
    "Sevilla": "Andalucía", "Soria": "Castilla y León", "Tarragona": "Cataluña",
    "Teruel": "Aragón", "Toledo": "Castilla-La Mancha", "Valencia": "Comunitat Valenciana",
    "Valladolid": "Castilla y León", "Zamora": "Castilla y León", "Zaragoza": "Aragón",
}  # fmt: skip

OTROS_NOMBRES = {
    "alacant": "Alicante", "araba": "Álava", "castello": "Castellón", "vizcaya": "Bizkaia",
    "guipuzcoa": "Gipuzkoa", "gerona": "Girona", "lerida": "Lleida", "orense": "Ourense",
    "la coruna": "A Coruña", "coruna": "A Coruña", "baleares": "Illes Balears",
    "islas baleares": "Illes Balears", "principado de asturias": "Asturias",
    "region de murcia": "Murcia", "rioja": "La Rioja", "los realejos": "Santa Cruz de Tenerife",
    "benabarre y tolva": "Huesca", "tenerife": "Santa Cruz de Tenerife",
    # Capitales y ciudades que no se llaman como su provincia
    "bilbao": "Bizkaia", "vitoria-gasteiz": "Álava", "vitoria": "Álava",
    "donostia": "Gipuzkoa", "san sebastian": "Gipuzkoa", "donostia/san sebastian": "Gipuzkoa",
    "oviedo": "Asturias", "gijon": "Asturias", "santander": "Cantabria",
    "pamplona": "Navarra", "pamplona/iruna": "Navarra", "logrono": "La Rioja",
    "palma": "Illes Balears", "las palmas de gran canaria": "Las Palmas",
    "castello de la plana": "Castellón", "castellon de la plana": "Castellón",
}  # fmt: skip

UNIVERSIDADES = {
    "Alcalá": "Madrid", "Jaume I": "Castellón", "Santiago de Compostela": "A Coruña",
    "Vigo": "Pontevedra", "Rey Juan Carlos": "Madrid", "Complutense": "Madrid",
    "Carlos III": "Madrid", "Politécnica de Madrid": "Madrid", "Autónoma de Madrid": "Madrid",
    "Autónoma de Barcelona": "Barcelona", "Pompeu Fabra": "Barcelona",
    "Politécnica de Catalu": "Barcelona", "Politècnica de Catalunya": "Barcelona",
    "Rovira i Virgili": "Tarragona", "La Laguna": "Santa Cruz de Tenerife",
    "Las Palmas de Gran Canaria": "Las Palmas", "Pablo de Olavide": "Sevilla",
    "Cartagena": "Murcia", "Miguel Hernández": "Alicante", "Oviedo": "Asturias",
    "Pública de Navarra": "Navarra", "Internacional de Andalucía": "Sevilla",
    "València": "Valencia", "Illes Balears": "Illes Balears", "Extremadura": None,
    "Castilla-La Mancha": None, "País Vasco": None, "Educación a Distancia": None,
    "Internacional Menéndez Pelayo": None,
}  # fmt: skip


def llano(texto: str) -> str:
    sin = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in sin if unicodedata.category(c) != "Mn").strip()


_INDICE = {llano(p): p for p in PROVINCIAS} | OTROS_NOMBRES


def provincia(nombre: str) -> str | None:
    """«Alicante/Alacant» → Alicante."""
    entero = llano(nombre)
    if entero in _INDICE:
        return _INDICE[entero]
    for parte in entero.split("/"):
        if parte.strip() in _INDICE:
            return _INDICE[parte.strip()]
    return None


def de_entidad(entidad: str) -> str | None:
    """Provincia de «Ayuntamiento de Lagartera (Toledo)» o «Diputación Foral de Álava»."""
    for entre in re.findall(r"\(([^)]+)\)", entidad):
        if hallada := provincia(entre):
            return hallada
    limpio = re.sub(r"\([^)]*\)", "", entidad)
    for trozo in limpio.split(","):
        resto = trozo.strip()
        while m := re.search(r"(?:\bde la |\bde |\bdel )(.+)", resto):
            resto = m[1].strip()
            if hallada := provincia(resto):
                return hallada
    return None


def de_universidad(nombre: str) -> str | None:
    for trozo, donde in UNIVERSIDADES.items():
        if trozo in nombre:
            return donde
    return de_entidad(nombre)
