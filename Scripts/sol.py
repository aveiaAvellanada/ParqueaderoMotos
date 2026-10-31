"""Posición del sol en Florencia, Caquetá (algoritmo de la NOAA) y su rotación para la luz direccional de Unreal.

Sistema del nivel: +X Este, +Y Sur, +Z arriba (el norte geográfico es -Y; confirmado por Camilo en Google Maps:
el lado angosto cercano a la caseta es el norte y la caseta queda al oeste).
Yaw de Unreal: 0 = Este, 90 = Sur, 180 = Oeste, -90 = Norte.
"""
import datetime as dt
import math

LATITUD = 1.61          # ° N
LONGITUD = -75.61       # ° (oeste negativo)
ZONA_HORARIA = -5       # UTC-5, sin horario de verano


def posicion(fecha_hora):
    """(elevación, azimut) del sol en grados para una fecha y hora local (datetime sin zona).

    Azimut medido desde el norte en sentido horario (N = 0, E = 90, S = 180, O = 270).
    """
    dia = fecha_hora.timetuple().tm_yday
    hora = fecha_hora.hour + fecha_hora.minute / 60 + fecha_hora.second / 3600
    g = 2 * math.pi / 365 * (dia - 1 + (hora - 12) / 24)            # año fraccional
    ecuacion_tiempo = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                                - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    t_solar = hora * 60 + ecuacion_tiempo + 4 * LONGITUD - 60 * ZONA_HORARIA   # minutos
    angulo_horario = math.radians(t_solar / 4 - 180)
    lat = math.radians(LATITUD)
    cos_zen = math.sin(lat) * math.sin(decl) + math.cos(lat) * math.cos(decl) * math.cos(angulo_horario)
    zen = math.acos(max(-1.0, min(1.0, cos_zen)))
    elev = 90 - math.degrees(zen)
    # Azimut (desde el norte, horario).
    seno_zen = math.sin(zen) or 1e-9
    cos_az = (math.sin(lat) * math.cos(zen) - math.sin(decl)) / (math.cos(lat) * seno_zen)
    az = math.degrees(math.acos(max(-1.0, min(1.0, -cos_az))))   # 0..180 desde el norte
    if angulo_horario > 0:   # tarde: el sol está al oeste
        az = 360 - az
    return elev, az


def rotacion_luz(elevacion, azimut):
    """Rotación (pitch, yaw, roll) de la luz direccional: apunta desde el sol hacia el suelo."""
    yaw_hacia_sol = azimut - 90          # N=0 -> -90 (-Y), E=90 -> 0 (+X)
    return -elevacion, (yaw_hacia_sol + 180 + 180) % 360 - 180, 0.0


if __name__ == "__main__":
    for fecha in (dt.date(2026, 3, 20), dt.date(2026, 6, 21), dt.date(2026, 12, 21)):
        print(f"== {fecha}")
        for h in (6, 7, 9, 12, 15, 17, 18):
            e, a = posicion(dt.datetime.combine(fecha, dt.time(h)))
            p, y, _ = rotacion_luz(e, a)
            dir_sol = "este" if 45 <= a < 135 else "oeste" if 225 <= a < 315 else "norte" if a >= 315 or a < 45 else "sur"
            print(f"  {h:02d}:00 elevacion {e:6.1f}  azimut {a:6.1f} ({dir_sol:<5}) -> luz pitch {p:6.1f} yaw {y:7.1f}")
