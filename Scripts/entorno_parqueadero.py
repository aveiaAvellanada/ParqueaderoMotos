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

# --- Caseta (Camilo: empieza en (-1, 13), 4 m de ancho y 5 m de largo; forma según su foto) ----
# Paredes de x0 a x1 (ancho, Oeste-Este) y de y0 a y1 (largo, Norte-Sur). Techo de dos aguas con la cumbrera
# Norte-Sur; el alero Este es largo y cubre la placa del frente, como en la foto. Alturas estimadas de la foto
# (la puerta mide ~2/3 de la altura del alero).
CASETA = dict(x0=-500, x1=-100, y0=1300, y1=1800, alto=300, cumbrera=380,
              alero_este=120, alero_oeste=40, alero_norte=40, alero_sur=40,
              placa=dict(x0=-520, x1=-50, y0=1220, y1=1820, alto=12))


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

POSTES = [  # yaw/pitch iniciales de la cámara: hacia el centro del lote (cobertura_camaras.py los ajusta)
    dict(poste="Poste_A", camara="CamaraVigilancia_A", reflector="Reflector_A", numero=1, x=-100, y=1200, alto=1000,
         yaw_reflector=0.0),
    dict(poste="Poste_B", camara="CamaraVigilancia_B", reflector="Reflector_B", numero=2, x=-100, y=3100, alto=1200,
         yaw_reflector=0.0),
    dict(poste="Poste_C", camara="CamaraVigilancia_C", reflector="Reflector_C", numero=3, x=2807, y=1188, alto=1000,
         yaw_reflector=180.0),
]
for _p in POSTES:
    _p["z_reflector"] = _p["alto"] - REFLECTOR_BAJO_PUNTA
    _p["z_camara"] = _p["z_reflector"] - CAMARA_BAJO_REFLECTOR
    _dx, _dy = CENTRO_LOTE[0] - _p["x"], CENTRO_LOTE[1] - _p["y"]
    _p["yaw0"] = round(math.degrees(math.atan2(_dy, _dx)), 1)
    _p["pitch0"] = round(-math.degrees(math.atan2(_p["z_camara"], math.hypot(_dx, _dy))), 1)
RUTA_CAMARAS_AJUSTADAS = Path(__file__).resolve().parent / "datos" / "camaras_ajustadas.json"


def camaras():
    """Postes con la pose de su cámara: la ajustada (Scripts/cobertura_camaras.py) si existe y corresponde a la
    posición actual del poste; si no, la inicial."""
    ajustes = json.loads(RUTA_CAMARAS_AJUSTADAS.read_text(encoding="utf-8")) if RUTA_CAMARAS_AJUSTADAS.exists() else {}
    out = []
    for p in POSTES:
        a = ajustes.get(p["camara"], {})
        if a.get("poste_xyz") != [p["x"], p["y"], p["z_camara"]]:
            a = {}
        yaw, pitch = a.get("yaw", p["yaw0"]), a.get("pitch", p["pitch0"])
        cx = p["x"] + CAMARA_ADELANTE * math.cos(math.radians(yaw))
        cy = p["y"] + CAMARA_ADELANTE * math.sin(math.radians(yaw))
        out.append(dict(p, yaw=yaw, pitch=pitch, cx=cx, cy=cy, cz=p["z_camara"]))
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
    (7, 2788, 680), (8, 2805, 1467), (9, 1401, 4621), (10, 800, 4618), (11, 354, 4624), (12, -129, 4611),
]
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
