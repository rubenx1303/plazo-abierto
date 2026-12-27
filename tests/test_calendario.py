import datetime as dt

import pytest

from plazo import calendario
from plazo.calendario import cierre

D = dt.date


@pytest.mark.parametrize(
    "publicado, cantidad, unidad, esperado",
    [
        # Por medio caen la Inmaculada y Navidad.
        (D(2026, 12, 1), 20, "hábiles", D(2026, 12, 31)),
        # Año Nuevo y Reyes.
        (D(2026, 12, 23), 10, "hábiles", D(2027, 1, 11)),
        # Publicado en sábado: el primer día que cuenta es el lunes.
        (D(2026, 11, 14), 20, "hábiles", D(2026, 12, 14)),
        # El vigésimo día natural es domingo y pasa al lunes.
        (D(2026, 11, 16), 20, "naturales", D(2026, 12, 7)),
        # Los naturales sí cuentan los festivos.
        (D(2026, 12, 24), 20, "naturales", D(2027, 1, 13)),
        # Un mes desde el 31 de enero termina el último día de febrero, que es domingo en 2027.
        (D(2027, 1, 31), 1, "meses", D(2027, 3, 1)),
    ],
)
def test_cierre(publicado, cantidad, unidad, esperado):
    assert cierre(publicado, cantidad, unidad) == esperado


def test_sin_calendario_no_se_inventa():
    with pytest.raises(calendario.SinCalendario):
        cierre(D(2035, 3, 1), 20, "hábiles")


def test_leer_resolucion_solo_los_nacionales():
    parrafos = [
        "Diciembre: Todos los sábados y domingos del mes.",
        "Día 7: Inhábil en la Comunidad de Madrid.",
        "Día\u00a08: Inhábil en todo el territorio nacional.",
        "Día 25: Inhábil en todo el territorio nacional.",
    ]
    assert calendario.leer_resolucion(parrafos) == ["12-08", "12-25"]
