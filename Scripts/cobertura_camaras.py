"""Ajusta yaw/pitch de la cámara B para cubrir lo que no ven las otras y documenta qué cubre cada una.

Uso: pipeline\\.venv\\Scripts\\python.exe Scripts\\cobertura_camaras.py

Modelo: el de cada cámara (pipeline/modelo_camara.py: FOV, centro óptico y lente de la imagen final de 1280 x 720), en
su poste a la altura de entorno_parqueadero.POSTES. Un puesto está cubierto si al menos 3 de 5 puntos de una moto
(centro y extremos, a 55 cm de altura) caen dentro de la imagen (con 2 % de margen) y la línea de visión no la cortan
las copas (elipsoides medidos en las mallas de arboles_mallas.py, con el radio al 85 % porque el follaje deja huecos),
los troncos ni la caseta.
Desde el 2026-11-11 las cámaras A y C tienen la pose de las reales 1 y 3 y no se mueven. Para la B se prueban yaw
inicial ±60° y pitch de -70° a -5° (paso 1°); gana la pose que más suma a lo que ven A y C, después la que más
puestos ve y, a igualdad, la más cercana a la inicial.

Escribe Scripts/datos/camaras_ajustadas.json (lo usa generar_entorno.py), docs/cobertura_camaras.md
y docs/capturas/fase2_cobertura_camaras.png.
"""
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from arboles_mallas import RUTA_DATOS as RUTA_ARBOLES  # noqa: E402
sys.path.insert(0, str(RAIZ.parent / "pipeline"))
import modelo_camara as mc  # noqa: E402
from entorno_parqueadero import (CAMARA_ADELANTE, CASETA,  # noqa: E402
                                 POSTES, RUTA_CAMARAS_AJUSTADAS, caseta_caja)
from layout_parqueadero import build_layout  # noqa: E402

Z_MOTO = 55
MARGEN = 0.02
MIN_PUNTOS = 3
YAW_RANGO, PITCH_RANGO = 60, (-70, -5)
FACTOR_COPA = 0.85


def obstaculos_arboles():
    """Copas como elipsoides [cx, cy, cz, r_horizontal, r_vertical] y troncos [x, y, radio, alto], de las mallas."""
    datos = json.loads(RUTA_ARBOLES.read_text(encoding="utf-8"))
    copas, troncos, nombres = [], [], []
    for n, a in datos.items():
        c = a["copa"]
        copas.append([c["cx"], c["cy"], (c["z0"] + c["z1"]) / 2, c["r"] * FACTOR_COPA, (c["z1"] - c["z0"]) / 2])
        troncos.append([a["x"], a["y"], a["radio_tronco"] * 0.8, a["hojas_desde"]])
        nombres.append(n)
    return np.array(copas, float), np.array(troncos, float), nombres


def puntos_moto(s):
    """5 puntos por puesto: centro y ±80 cm a lo largo / ±30 cm a lo ancho (eje largo = yaw del puesto)."""
    c, sn = math.cos(math.radians(s["yaw"])), math.sin(math.radians(s["yaw"]))
    return [(s["cx"] + a * c - b * sn, s["cy"] + a * sn + b * c, Z_MOTO)
            for a, b in ((0, 0), (80, 0), (-80, 0), (0, 30), (0, -30))]


def copas_que_contienen(cam, copas):
    d = (copas[:, :3] - cam) / copas[:, [3, 3, 4]]
    return np.linalg.norm(d, axis=1) < 1


def tapados_por_troncos(cam, P, troncos):
    """Máscara de puntos cuya línea de visión corta algún tronco (cilindro vertical [x, y, radio, alto])."""
    D = P - cam                                       # (N, 3)
    d2 = D[:, :2]
    L2 = np.maximum((d2 ** 2).sum(1), 1e-9)
    C = troncos[:, :2] - cam[:2]                      # (M, 2)
    t = np.clip((d2 @ C.T) / L2[:, None], 0, 1)       # punto del rayo (en planta) más cercano al eje
    cerca = d2[:, None, :] * t[..., None] - C[None]
    z = cam[2] + D[:, 2:3] * t                        # altura del rayo en ese punto
    return (((cerca ** 2).sum(-1) < troncos[None, :, 2] ** 2) & (z >= 0) & (z <= troncos[None, :, 3])).any(1)


def ocultos(cam, P, copas, caja, troncos=None):
    """Máscara de puntos cuya línea de visión desde `cam` corta alguna copa (elipsoide), tronco o la caja (caseta).

    Las copas que contienen a la cámara no cuentan (desde dentro del follaje se sigue viendo entre las hojas).
    """
    tapa_troncos = tapados_por_troncos(cam, P, troncos) if troncos is not None else np.zeros(len(P), bool)
    copas = copas[~copas_que_contienen(cam, copas)]
    tapa = np.zeros(len(P), bool)
    for cx, cy, cz, rh, rv in copas:
        # Escalar Z para que el elipsoide sea una esfera de radio rh (la intersección con el segmento no cambia).
        k = np.array([1.0, 1.0, rh / rv])
        D = (P - cam) * k
        C = (np.array([cx, cy, cz]) - cam) * k
        t = np.clip((D @ C) / (D ** 2).sum(1), 0, 1)
        tapa |= ((D * t[:, None] - C) ** 2).sum(1) < rh ** 2
    # Caja: método de las placas.
    with np.errstate(divide="ignore", invalid="ignore"):
        t0 = (caja[0] - cam) / D
        t1 = (caja[1] - cam) / D
    tmin = np.nanmax(np.minimum(t0, t1), 1)
    tmax = np.nanmin(np.maximum(t0, t1), 1)
    return tapa | tapa_troncos | ((tmax >= np.maximum(tmin, 0)) & (tmin <= 1))


def en_cuadro(letra, cam, rotacion, P):
    """Puntos que caen dentro de la imagen final de la cámara (con su lente), con MARGEN de borde."""
    m = mc.modelo(letra)
    uv, z = m.camara(cam, rotacion).proyectar(P)
    uv = m.lente.distorsionar(uv)
    w, h = m.lente.w, m.lente.h
    mx, my = w * MARGEN / 2, h * MARGEN / 2
    return (z > 10) & (uv[:, 0] >= mx) & (uv[:, 0] <= w - mx) & (uv[:, 1] >= my) & (uv[:, 1] <= h - my)


def pos_camara(p, yaw):
    if p.get("lente"):                  # cámara real: el lente está donde se calibró
        return np.array(p["lente"], float)
    return np.array([p["x"] + CAMARA_ADELANTE * math.cos(math.radians(yaw)),
                     p["y"] + CAMARA_ADELANTE * math.sin(math.radians(yaw)), p["z_camara"]])


def rangos(ids):
    """[1,2,3,7,8] -> '1-3, 7-8'"""
    out, ini = [], None
    for i, v in enumerate(ids):
        if ini is None:
            ini = v
        if i == len(ids) - 1 or ids[i + 1] != v + 1:
            out.append(f"{ini}" if ini == v else f"{ini}-{v}")
            ini = None
    return ", ".join(out)


def main():
    d = build_layout()
    puestos = d["puestos"]
    P = np.array([pt for s in puestos for pt in puntos_moto(s)], float)       # (5N, 3)
    esferas, troncos, nombres = obstaculos_arboles()
    caja = tuple(np.array(v, float) for v in caseta_caja())

    resultados = {}
    vistos_fijas = np.zeros(len(puestos), bool)
    # Las reales primero: la B se apunta a lo que ellas no ven.
    for p in sorted(POSTES, key=lambda p: not p.get("real")):
        letra = p["camara"][-1]
        # La oclusión casi no cambia con los 25 cm de desplazamiento del lente: se calcula una vez.
        oc = ocultos(pos_camara(p, p["yaw0"]), P, esferas, caja, troncos)

        def cubiertos(yaw, pitch, roll=0.0):
            ok = en_cuadro(letra, pos_camara(p, yaw), (pitch, yaw, roll), P) & ~oc
            return ok.reshape(len(puestos), 5).sum(1) >= MIN_PUNTOS

        if p.get("real"):
            pitch, yaw, roll = p["rotacion_real"]
            ini = fin = cubiertos(yaw, pitch, roll)
            vistos_fijas |= fin
        else:
            roll = 0.0
            ini = cubiertos(p["yaw0"], p["pitch0"])
            mejor = ((ini & ~vistos_fijas).sum(), ini.sum(), 0.0, p["yaw0"], p["pitch0"])
            for yaw in np.arange(p["yaw0"] - YAW_RANGO, p["yaw0"] + YAW_RANGO + 0.01, 1.0):
                for pitch in np.arange(PITCH_RANGO[0], PITCH_RANGO[1] + 0.01, 1.0):
                    c = cubiertos(yaw, pitch)
                    nuevos, n = (c & ~vistos_fijas).sum(), c.sum()
                    dist = abs(yaw - p["yaw0"]) + abs(pitch - p["pitch0"])
                    if (nuevos, n, -dist) > (mejor[0], mejor[1], -mejor[2]):
                        mejor = (nuevos, n, dist, float(yaw), float(pitch))
            _, _, _, yaw, pitch = mejor
            fin = cubiertos(yaw, pitch)
        ids = [s["id"] for s, c in zip(puestos, fin) if c]
        dentro = [n for n, c in zip(nombres, copas_que_contienen(pos_camara(p, p["yaw0"]), esferas)) if c]
        lente = pos_camara(p, yaw)
        troncos_cerca = sorted((round(math.hypot(t[0] - lente[0], t[1] - lente[1])), n) for n, t in zip(nombres, troncos)
                               if math.hypot(t[0] - lente[0], t[1] - lente[1]) < 500
                               and en_cuadro(letra, lente, (pitch, yaw, roll), np.array([[t[0], t[1], 200.0]]))[0])
        resultados[p["camara"]] = dict(
            poste=p["poste"], poste_xyz=[p["x"], p["y"], p["z_camara"]], real=p.get("real"), dentro_de_copas=dentro,
            troncos_en_cuadro_a_menos_de_5m=[f"{n} ({dist} cm)" for dist, n in troncos_cerca],
            yaw0=p["yaw0"], pitch0=p["pitch0"], yaw=round(((yaw + 180) % 360) - 180, 1),
            pitch=round(pitch, 3), roll=round(roll, 3), cubiertos_inicial=int(ini.sum()), cubiertos=len(ids),
            ocultos_por_obstaculos=int((oc.reshape(len(puestos), 5).sum(1) > 5 - MIN_PUNTOS).sum()),
            puestos=ids)
        print(f"{p['camara']}: inicial yaw {p['yaw0']} pitch {p['pitch0']} -> {int(ini.sum())} puestos; "
              f"ajustada yaw {resultados[p['camara']]['yaw']} pitch {pitch} -> {len(ids)} puestos; "
              f"troncos en cuadro a < 5 m: {resultados[p['camara']]['troncos_en_cuadro_a_menos_de_5m']}")

    resultados = {p["camara"]: resultados[p["camara"]] for p in POSTES}
    RUTA_CAMARAS_AJUSTADAS.write_text(json.dumps(resultados, indent=1), encoding="utf-8")
    union = set().union(*(set(r["puestos"]) for r in resultados.values()))
    print(f"Union: {len(union)} de {len(puestos)} puestos cubiertos por al menos una camara")
    escribir_reporte(d, resultados, union)
    dibujar(d, resultados, esferas)


def escribir_reporte(d, res, union):
    puestos = d["puestos"]
    modulos = list(dict.fromkeys(s["modulo"] for s in puestos))
    lineas = [
        "# Cobertura de las cámaras de vigilancia",
        "",
        "Generado por `Scripts/cobertura_camaras.py`. Modelo: el de cada cámara (`pipeline/modelo_camara.py`: FOV,",
        "centro óptico y lente de la imagen final). A y C tienen la pose calibrada de las cámaras reales 1 y 3",
        "(`pipeline/camaras_reales.json`) y no se mueven; B, que no existe en el lote real, se apunta a lo que no ven",
        "A y C. Un puesto cuenta como cubierto si ≥ 3 de 5 puntos de una moto a 55 cm de altura están en la imagen y",
        "no los tapan copas (elipsoides al 85 % del radio medido en las mallas), troncos ni la caseta. Es una",
        "aproximación: el follaje real deja ver entre las hojas.",
        *([] if not any(r["dentro_de_copas"] for r in res.values()) else [
            "",
            "**Aviso:** hay cámaras dentro de copas (no cuentan como obstáculo): " + "; ".join(
                f"{cam}: {', '.join(r['dentro_de_copas'])}"
                                     for cam, r in res.items() if r["dentro_de_copas"]) + "."]),
        "",
        "| Cámara | Yaw / pitch inicial | Puestos (inicial) | Yaw / pitch ajustado | Puestos (ajustado) |",
        "|---|---|---|---|---|",
    ]
    for cam, r in res.items():
        lineas.append(f"| {cam} | {r['yaw0']}° / {r['pitch0']}° | {r['cubiertos_inicial']} | "
                      f"{r['yaw']}° / {r['pitch']}° | {r['cubiertos']} |")
    lineas += ["", "Troncos dentro del cuadro a menos de 5 m del lente (cruzan la imagen como franjas verticales):", ""]
    for cam, r in res.items():
        lineas.append(f"- {cam}: {', '.join(r['troncos_en_cuadro_a_menos_de_5m']) or 'ninguno'}")
    lineas += ["", f"**Unión:** {len(union)} de {len(puestos)} puestos los ve al menos una cámara; "
               f"{len(puestos) - len(union)} no los ve ninguna.", "", "## Puestos por cámara y módulo", "",
               "| Módulo | " + " | ".join(res) + " | Ninguna |", "|---|" + "---|" * (len(res) + 1)]
    for m in modulos:
        ids = [s["id"] for s in puestos if s["modulo"] == m]
        fila = [f"{sum(i in r['puestos'] for i in ids)}/{len(ids)}" for r in res.values()]
        fila.append(str(sum(i not in union for i in ids)))
        lineas.append(f"| {m} | " + " | ".join(fila) + " |")
    lineas += ["", "## Listas (números de Puesto_###)", ""]
    for cam, r in res.items():
        lineas.append(f"- **{cam}**: {rangos(r['puestos'])}")
    sin = sorted(set(s["id"] for s in puestos) - union)
    lineas.append(f"- **Sin cobertura**: {rangos(sin) if sin else 'ninguno'}")
    (RAIZ.parent / "docs" / "cobertura_camaras.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def dibujar(d, res, esferas, s=0.2):
    """Plano con cada puesto coloreado por cuántas cámaras lo ven, postes, caseta, copas y campo de visión."""
    x0, y0, x1, y1 = -1300, -700, 3500, 5000
    w, h = int((x1 - x0) * s), int((y1 - y0) * s)
    img = np.full((h, w, 3), 255, np.uint8)

    def p(x, y):
        return int(round((x - x0) * s)), int(round((y - y0) * s))

    capa = img.copy()
    for e in esferas:
        cv2.circle(capa, p(e[0], e[1]), int(e[3] / FACTOR_COPA * s), (90, 160, 90), -1)
    img = cv2.addWeighted(capa, 0.35, img, 0.65, 0)
    lx, ly = d["lote"]
    cv2.rectangle(img, p(0, 0), p(lx, ly), (150, 150, 150), -1)
    cv2.rectangle(img, p(CASETA["x0"], CASETA["y0"]), p(CASETA["x1"], CASETA["y1"]), (110, 110, 110), -1)
    cv2.putText(img, "Caseta", p(CASETA["x0"] + 80, (CASETA["y0"] + CASETA["y1"]) / 2), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
    colores = {0: (60, 60, 220), 1: (40, 200, 240), 2: (120, 220, 120), 3: (40, 150, 40)}
    for st in d["puestos"]:
        n = sum(st["id"] in r["puestos"] for r in res.values())
        r = st["rect"]
        cv2.rectangle(img, p(r[0] + 5, r[1] + 5), p(r[2] - 5, r[3] - 5), colores[n], -1)
    tonos = [(200, 60, 0), (0, 0, 200), (160, 0, 160)]
    for (cam, r), color, poste in zip(res.items(), tonos, POSTES):
        c = pos_camara(poste, r["yaw"])
        for lado in (-1, 1):
            a = math.radians(r["yaw"] + lado * mc.modelo(cam[-1]).fov_h / 2)
            cv2.line(img, p(c[0], c[1]), p(c[0] + 5000 * math.cos(a), c[1] + 5000 * math.sin(a)), color, 1)
        cv2.circle(img, p(poste["x"], poste["y"]), 6, color, -1)
        cv2.putText(img, f"{cam[-1]} ({r['cubiertos']})", p(poste["x"] + 60, poste["y"] - 60),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
    for i, (n, txt) in enumerate([(0, "ninguna camara"), (1, "1 camara"), (2, "2 camaras"), (3, "3 camaras")]):
        cv2.rectangle(img, (10, h - 95 + i * 22), (28, h - 80 + i * 22), colores[n], -1)
        cv2.putText(img, txt, (34, h - 82 + i * 22), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1)
    cv2.putText(img, "N", (w // 2, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 200), 2)
    cv2.imwrite(str(RAIZ.parent / "docs" / "capturas" / "fase2_cobertura_camaras.png"), img)


if __name__ == "__main__":
    main()
