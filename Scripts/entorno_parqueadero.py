"""Datos del entorno (sección 5 de docs/ESPECIFICACION_PARQUEADERO_UNREAL.md).

Mismo sistema que el lote: cm, origen = esquina NO del lote, +X Este, +Y Sur, +Z arriba.

Desde el 2026-11-01 la caseta, los postes y los árboles salen de lo que Camilo marcó sobre
docs/capturas/vista_superior.png (posiciones leídas de su imagen con ~10 cm de precisión) y de sus medidas.
"""
import json
import math
import random
from pathlib import Path

# --- Terreno ---------------------------------------------------------------------------------
TERRENO_LADO = 400000         # plano de 4 km centrado en el lote: el borde queda bajo el horizonte de cualquier vista
TERRENO_Z = -2                # bajo el piso del lote (Z = 0) para no pelear con él

# --- Caseta ------------------------------------------------------------------------------------
# Paredes de x0 a x1 (ancho, Oeste-Este) y de y0 a y1 (largo, Norte-Sur); alto: donde el techo cruza la línea de las
# paredes Este y Oeste. Techo de dos aguas de lámina metálica trapezoidal, con la cumbrera Norte-Sur y un porche al
# Norte (la foto de Camilo, docs/referencias/caseta_foto.webp). Desde el 2026-11-11, medida en el video con la
# calibración de las cámaras reales: alero Este en x = -143 a 3,26 m (rayos de las dos cámaras), cumbrera a ~4,55 m,
# techo de y = 1280 a 2150 y paredes de y = 1432 a 2068 (cámara 3, bordes del grafiti de la pared Este). El ancho de 4 m es el que dio Camilo; con él la
# pared Este queda a 80 cm del alero (asumido: ninguna cámara la ve de frente). En el techo, una varilla de ~1 m
# (cámara 1).
CASETA = dict(x0=-623, x1=-223, y0=1432, y1=2068, alto=363, cumbrera=455,
              alero_este=80, alero_oeste=40, alero_norte=152, alero_sur=82,
              placa=dict(x0=-643, x1=-203, y0=1295, y1=2095, alto=12),
              varilla=dict(x=-235, y=1655, arriba=457, lado=3))


def caseta_caja():
    """Caja que ocupa la caseta con el techo y los aleros: (min, max) en cm."""
    c = CASETA
    return ((c["x0"] - c["alero_oeste"], c["y0"] - c["alero_norte"], 0.0),
            (c["x1"] + c["alero_este"], c["y1"] + c["alero_sur"], float(c["cumbrera"]) + 5))


# --- Entrada (Camilo, 2026-11-01) --------------------------------------------------------------
# "Entre los primeros 2 slots junto a la caseta [...] después del árbol a la esquina": por el borde oeste, desde el
# árbol 1 (tronco en y = 798, radio ~30) hasta la esquina noroeste. Es una carretera de asfalto de dos carriles (imagen
# docs/referencias/carretera.webp): un ramal corto que sale del lote hacia el Oeste y desemboca en T en una vía
# principal Norte-Sur (asumida: Camilo solo pidió que no quedara sin llevar a ninguna parte).
ENTRADA = dict(x0=-1400, x1=0, y0=0, y1=740)     # el ramal, hasta el borde este de la carretera
CARRETERA = dict(x0=-2140, x1=-1400, y0=-9000, y1=16000)   # sale del cuadro de la cámara C por los dos lados
RADIO_CRUCE = 350             # curva de las esquinas del cruce
CARRIL_RAMAL = 185            # cm del centro del ramal al eje de cada carril
LIBRE_VEGETACION = 120        # sin plantas ni árboles a menos de esto de la calzada


def en_entrada(x, y, radio=0.0):
    """True si un círculo en (x, y) toca la calzada del ramal o de la carretera, más su holgura sin plantas."""
    m = LIBRE_VEGETACION + radio
    return any(e["x0"] - m < x < e["x1"] + m and e["y0"] - m < y < e["y1"] + m for e in (ENTRADA, CARRETERA))


# --- Postes, cámaras y reflectores ------------------------------------------------------------
# Camilo: poste 1 en (-1, 12) de 10 m; poste 2 de 12 m; poste 3 igual al 1. Desde la punta: 3 m más abajo un
# reflector y 1,5 m más abajo la cámara. Cada reflector es un LED de 50 W de luz blanca apuntando "recto" al
# parqueadero: perpendicular al borde del lote, inclinado hacia abajo.
POSTE_DIAMETRO = 20
CAMARA_CUERPO = (30, 12, 12)  # largo (hacia atrás desde el lente) x ancho x alto
CAMARA_ADELANTE = 25          # el lente queda 25 cm delante del eje del poste, hacia donde mira
CAMARA_HFOV = 90.0
CAMARA_ASPECTO = 16 / 9
CENTRO_LOTE = (1320, 2264, 0)
REFLECTOR_BAJO_PUNTA = 300
CAMARA_BAJO_REFLECTOR = 150
REFLECTOR_CAJA = (8, 30, 24)  # fondo x ancho x alto de la carcasa
REFLECTOR_ADELANTE = 30       # centro de la carcasa delante del eje del poste
REFLECTOR_PITCH = -35.0       # inclinación hacia abajo (asumida): el eje toca el piso a ~10 m del poste
REFLECTOR_LUMENES = 5000.0    # 50 W x ~100 lm/W (LED)
REFLECTOR_TEMPERATURA = 6000  # K, luz blanca
REFLECTOR_CONOS = (40.0, 60.0)  # semiángulos interior y exterior (haz de ~120°, típico de reflector LED)
REFLECTOR_ALCANCE = 4000      # cm (radio de atenuación)

# Desde el 2026-11-11 las cámaras A y C son las reales 1 y 3 (pipeline/camaras_reales.json, calibradas con el video del
# 2026-11-09): el lente queda donde está el de la real, con su giro (también el roll), y el poste detrás, a
# CAMARA_ADELANTE. La 1 está en un poste junto al extremo Norte de la caseta (se ve en la cámara 3). La B todavía no
# existe en el lote real: se queda en su poste y cobertura_camaras.py la apunta.
RUTA_CAMARAS_REALES = Path(__file__).resolve().parent.parent / "pipeline" / "camaras_reales.json"


def camaras_reales():
    """{letra del simulador: calibración de la cámara real que le corresponde}."""
    datos = json.loads(RUTA_CAMARAS_REALES.read_text(encoding="utf-8"))
    return {v["parecida"]: dict(v, nombre=k) for k, v in datos.items() if not k.startswith("_") and v.get("parecida")}


POSTES = [  # yaw/pitch iniciales de la cámara: hacia el centro del lote (cobertura_camaras.py ajusta las que no son reales)
    dict(poste="Poste_A", camara="CamaraVigilancia_A", reflector="Reflector_A", numero=1, x=-100, y=1200, alto=1000,
         yaw_reflector=0.0),
    dict(poste="Poste_B", camara="CamaraVigilancia_B", reflector="Reflector_B", numero=2, x=-100, y=3100, alto=1200,
         yaw_reflector=0.0),
    dict(poste="Poste_C", camara="CamaraVigilancia_C", reflector="Reflector_C", numero=3, x=2807, y=1188, alto=1000,
         yaw_reflector=180.0),
]
# El poste de la cámara 1 se ve en la cámara 3 justo al Norte del techo de la caseta: está más atrás que los 25 cm de
# CAMARA_ADELANTE (sobre el rayo de la cámara 3 y fuera del techo), así que la cámara va en un brazo de ~1,6 m.
POSTE_REAL = {"A": (-390.0, 1268.0)}
for _p in POSTES:
    _real = camaras_reales().get(_p["camara"][-1])
    if _real:
        (_lx, _ly, _lz), (_pitch, _yaw, _roll) = _real["ubicacion"], _real["rotacion"]
        _x, _y = POSTE_REAL.get(_p["camara"][-1], (_lx - CAMARA_ADELANTE * math.cos(math.radians(_yaw)),
                                                     _ly - CAMARA_ADELANTE * math.sin(math.radians(_yaw))))
        _p.update(real=_real["nombre"], x=round(_x, 1), y=round(_y, 1),
                  alto=round(_lz + CAMARA_BAJO_REFLECTOR + REFLECTOR_BAJO_PUNTA, 1),
                  lente=(_lx, _ly, _lz), rotacion_real=(_pitch, _yaw, _roll))
    _p["z_reflector"] = _p["alto"] - REFLECTOR_BAJO_PUNTA
    _p["z_camara"] = _p["z_reflector"] - CAMARA_BAJO_REFLECTOR
    _dx, _dy = CENTRO_LOTE[0] - _p["x"], CENTRO_LOTE[1] - _p["y"]
    _p["yaw0"] = round(math.degrees(math.atan2(_dy, _dx)), 1)
    _p["pitch0"] = round(-math.degrees(math.atan2(_p["z_camara"], math.hypot(_dx, _dy))), 1)
RUTA_CAMARAS_AJUSTADAS = Path(__file__).resolve().parent / "datos" / "camaras_ajustadas.json"


def camaras():
    """Postes con la pose de su cámara (lente en cx, cy, cz; yaw, pitch, roll). Las reales, con su calibración; las
    otras, con la ajustada (Scripts/cobertura_camaras.py) si existe y corresponde a la posición actual del poste, y si
    no, con la inicial."""
    ajustes = json.loads(RUTA_CAMARAS_AJUSTADAS.read_text(encoding="utf-8")) if RUTA_CAMARAS_AJUSTADAS.exists() else {}
    out = []
    for p in POSTES:
        if p.get("real"):
            (cx, cy, cz), (pitch, yaw, roll) = p["lente"], p["rotacion_real"]
            out.append(dict(p, yaw=yaw, pitch=pitch, roll=roll, cx=cx, cy=cy, cz=cz))
            continue
        a = ajustes.get(p["camara"], {})
        if a.get("poste_xyz") != [p["x"], p["y"], p["z_camara"]]:
            a = {}
        yaw, pitch = a.get("yaw", p["yaw0"]), a.get("pitch", p["pitch0"])
        cx = p["x"] + CAMARA_ADELANTE * math.cos(math.radians(yaw))
        cy = p["y"] + CAMARA_ADELANTE * math.sin(math.radians(yaw))
        out.append(dict(p, yaw=yaw, pitch=pitch, roll=0.0, cx=cx, cy=cy, cz=p["z_camara"]))
    return out


def reflector(p):
    """Centro de la carcasa del reflector del poste `p` y su giro (pitch, yaw)."""
    yaw = p["yaw_reflector"]
    return ((p["x"] + REFLECTOR_ADELANTE * math.cos(math.radians(yaw)),
             p["y"] + REFLECTOR_ADELANTE * math.sin(math.radians(yaw)), p["z_reflector"]), (REFLECTOR_PITCH, yaw))


# --- Árboles ----------------------------------------------------------------------------------
# Modelos (Sketchfab, Recursos/arboles/<carpeta>): cada árbol tiene su propia malla, escalada para que mida
# lo pedido (scripts/arboles_mallas.py).
MODELOS_ARBOL = ["jabami_anime_tree_v1", "jabami_anime_tree_v2", "jabami_anime_tree_v3", "jabami_anime_tree_v4",
                 "jabami_anime_tree_v5"]
RAMAS_1_3 = 350               # Camilo: de la raíz a las primeras ramas, ~3,5 m (árboles 1 a 3)
RAMAS_4_12 = 300              # árboles 4 a 12: 3 m
ALTO_4_12 = (600, 1200)       # alturas distintas entre 6 y 12 m
HOLGURA_HOJAS = 50            # ninguna hoja a menos de 50 cm de un lente o un reflector
SEMILLA = 2026

# (número, x, y) en cm, marcados por Camilo. Árboles 1-3 con alto y radio de copa dados por él.
ARBOLES_MARCADOS = [
    (1, -257, 798), (2, -299, 3096), (3, 248, -203), (4, 2038, -196), (5, 2510, -186), (6, 2801, 176),
    (7, 2788, 680), (8, 3400, 1467), (9, 1401, 4621), (10, 800, 4618), (11, 354, 4624), (12, -129, 4611),
]
# El árbol 8 lo marcó Camilo en (2805, 1467), pero ahí quedaría delante de la cámara real 3 (en (3228, 1292), 6 m al Este
# del lote), tapando el centro de su imagen, y en el video no hay ningún árbol: se corrió 6 m al Este, detrás de su
# poste (2026-11-11).
ARBOLES_DADOS = {
    1: dict(alto=1200, radio=400, modelo="jabami_anime_tree_v2", yaw=35.0),
    2: dict(alto=800, radio=300, modelo="jabami_anime_tree_v3", yaw=200.0,
            poda=dict(poste="Poste_B")),   # podado del lado de la cámara: "no tapa la cámara"
    3: dict(alto=1200, radio=400, modelo="jabami_anime_tree_v2", yaw=160.0),
}
# Proporción radio de copa / alto de copa de cada modelo (medida en arboles_mallas.py) y altura natural:
# los árboles 4-12 usan el modelo de altura natural más cercana para no deformarlo.
PROPORCION = {"jabami_anime_tree_v1": 0.36, "jabami_anime_tree_v2": 0.45, "jabami_anime_tree_v3": 0.47,
              "jabami_anime_tree_v4": 0.36, "jabami_anime_tree_v5": 0.26}
ALTO_NATURAL = {"jabami_anime_tree_v1": 802, "jabami_anime_tree_v2": 1419, "jabami_anime_tree_v3": 641,
                "jabami_anime_tree_v4": 885, "jabami_anime_tree_v5": 1279}


def puntos_protegidos():
    """Lentes y reflectores (x, y, z, nombre): ninguna hoja debe acercarse a menos de HOLGURA_HOJAS."""
    out = []
    for p in camaras():
        out.append((p["cx"], p["cy"], p["cz"], p["camara"]))
        (rx, ry, rz), _ = reflector(p)
        out.append((rx, ry, rz, p["reflector"]))
    return out


def arboles():
    """Los 12 árboles: nombre, posición del tronco, alto, altura de las primeras ramas, radio de copa, modelo,
    giro y poda. Determinista (SEMILLA).

    Árboles 4-12: alturas distintas entre 6 y 12 m (separadas al menos 40 cm), modelo según la altura y radio de
    copa entre la proporción del modelo y 0,42 (±10 %). Si la copa alcanzaría un lente o un reflector, se reduce
    el radio.
    """
    rng = random.Random(SEMILLA)
    alturas = []
    while len(alturas) < 9:
        h = round(rng.uniform(*ALTO_4_12) / 10) * 10
        if all(abs(h - a) >= 40 for a in alturas):
            alturas.append(h)
    protegidos = puntos_protegidos()
    out = []
    for numero, x, y in ARBOLES_MARCADOS:
        if numero in ARBOLES_DADOS:
            d = dict(ARBOLES_DADOS[numero], ramas=RAMAS_1_3)
        else:
            alto = alturas[numero - 4]
            modelo = min(MODELOS_ARBOL, key=lambda m: abs(ALTO_NATURAL[m] - alto))
            ramas = RAMAS_4_12
            # Entre la proporción del modelo y la de un árbol tropical de copa ancha (0,42).
            radio = (PROPORCION[modelo] + 0.42) / 2 * (alto - ramas) * rng.uniform(0.9, 1.1)
            radio = max(radio, 150)
            d = dict(alto=alto, radio=round(radio), modelo=modelo, yaw=round(rng.uniform(0, 360), 1), ramas=ramas)
            # Copa sin acercarse a lentes ni reflectores que queden a su altura.
            for px, py, pz, _ in protegidos:
                if ramas - 50 <= pz <= alto + 50:
                    limite = math.hypot(px - x, py - y) - HOLGURA_HOJAS - 40   # 40: hojas que sobresalen del radio
                    d["radio"] = round(min(d["radio"], max(limite, 120)))
        out.append(dict(d, numero=numero, nombre=f"Arbol_{numero:02d}", x=x, y=y))
    return out


if __name__ == "__main__":
    for a in arboles():
        print(f"{a['nombre']}: ({a['x'] / 100:.2f}, {a['y'] / 100:.2f}) m, alto {a['alto'] / 100:.1f} m, ramas desde "
              f"{a['ramas'] / 100:.1f} m, radio {a['radio'] / 100:.2f} m, {a['modelo'][-2:]}, yaw {a['yaw']}"
              + (f", podado ({a['poda']['poste']})" if a.get("poda") else ""))
    for p in camaras():
        print(f"{p['poste']}: ({p['x']}, {p['y']}), alto {p['alto']}, reflector a {p['z_reflector']}, cámara a "
              f"{p['z_camara']}, yaw inicial {p['yaw0']}, pitch inicial {p['pitch0']}")
    c = CASETA
    print(f"caseta: {c['x1'] - c['x0']} x {c['y1'] - c['y0']} cm, alero {c['alto']}, cumbrera {c['cumbrera']}")
