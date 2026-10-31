"""Datos del entorno (sección 5 de docs/ESPECIFICACION_PARQUEADERO_UNREAL.md).

Mismo sistema que el lote: cm, origen = esquina NO del lote, +X Este, +Y Sur, +Z arriba.
Posiciones de caseta, postes y árboles medidas sobre foto satelital (±30 cm).
"""
import json
import math
import random
from pathlib import Path

# --- Terreno ---------------------------------------------------------------------------------
TERRENO_LADO = 400000         # plano de 4 km centrado en el lote: el borde queda bajo el horizonte de cualquier vista
TERRENO_Z = -2                # bajo el piso del lote (Z = 0) para no pelear con él

# --- Caseta (rectángulo trazado sobre la foto; altura asumida) --------------------------------
CASETA = dict(x0=-833, x1=-111, y0=792, y1=1833, alto=280)

# --- Postes y cámaras -------------------------------------------------------------------------
POSTE_DIAMETRO = 20
POSTE_ALTO = 620              # asumido: el poste sube hasta Z = 620
CAMARA_Z = 600
CAMARA_CUERPO = (30, 12, 12)  # largo (hacia atrás desde el lente) x ancho x alto
CAMARA_ADELANTE = 25          # el lente queda 25 cm delante del eje del poste, hacia donde mira
CAMARA_HFOV = 90.0
CAMARA_ASPECTO = 16 / 9
CENTRO_LOTE = (1320, 2264, 0)

POSTES = [  # yaw/pitch iniciales: apuntan al centro del lote (tabla 5.3)
    dict(poste="Poste_A", camara="CamaraVigilancia_A", x=-285, y=451, yaw0=48.5, pitch0=-13.9),
    dict(poste="Poste_B", camara="CamaraVigilancia_B", x=-410, y=3146, yaw0=-27.0, pitch0=-17.2),
    dict(poste="Poste_C", camara="CamaraVigilancia_C", x=2903, y=562, yaw0=132.9, pitch0=-14.5),
]
RUTA_CAMARAS_AJUSTADAS = Path(__file__).resolve().parent / "datos" / "camaras_ajustadas.json"

# --- Árboles ----------------------------------------------------------------------------------
RUTA_ARBOLES = Path(__file__).resolve().parent / "datos" / "arboles.json"
COLORES_COPA = ["#3F7A3C", "#356D36", "#4B8A45", "#2F6030", "#5A9250"]
COLOR_TRONCO = "#5A4433"
TRONCO_DIAMETRO = (30, 40)    # cm, crece con el radio de la copa
VARIACION_ESCALA = 0.05       # ±5 %
SEMILLA = 2026


COPA_BASE_MIN = 300           # la parte baja de las copas queda a ≥ 3 m del piso
COPA_HOLGURA_CAMARA = 100     # una copa que envuelve una cámara o queda a menos de 1 m de ella...
COPA_BASE_SOBRE_CAMARA = 650  # ...se sube hasta que su base quede a 6,5 m (decisión de Camilo, 2026-10-30)


def z_copa(r):
    """Altura del centro de la copa (450 + 0,6·r), subida si hace falta para que la base quede a ≥ 3 m."""
    return max(450 + 0.6 * r, COPA_BASE_MIN + r)


def camara_cercana(cx, cy, zc, r):
    """Cámara que la copa envuelve o tiene a menos de COPA_HOLGURA_CAMARA (None si ninguna).

    Se mide desde el eje del poste a la altura de la cámara, con el desplazamiento del lente como margen,
    para que no dependa del yaw ajustado.
    """
    for p in POSTES:
        if math.dist((cx, cy, zc), (p["x"], p["y"], CAMARA_Z)) < r + CAMARA_ADELANTE + COPA_HOLGURA_CAMARA:
            return p["camara"]
    return None


def camaras():
    """Postes con la pose de su cámara: la ajustada (Scripts/cobertura_camaras.py) si existe, si no la inicial."""
    ajustes = json.loads(RUTA_CAMARAS_AJUSTADAS.read_text(encoding="utf-8")) if RUTA_CAMARAS_AJUSTADAS.exists() else {}
    out = []
    for p in POSTES:
        a = ajustes.get(p["camara"], {})
        yaw, pitch = a.get("yaw", p["yaw0"]), a.get("pitch", p["pitch0"])
        cx = p["x"] + CAMARA_ADELANTE * math.cos(math.radians(yaw))
        cy = p["y"] + CAMARA_ADELANTE * math.sin(math.radians(yaw))
        out.append(dict(p, yaw=yaw, pitch=pitch, cx=cx, cy=cy, cz=CAMARA_Z))
    return out


def arboles():
    """Los 321 árboles del apéndice B listos para construir.

    La escala (±5 %) se aplica al radio de la copa y al grosor del tronco; la altura sale de z_copa() con
    el radio ya escalado (así la base de la copa nunca baja de 3 m) y el centro de la copa queda en el
    punto medido. Las copas que envuelven una cámara o quedan a menos de 1 m se suben hasta que su base
    quede a COPA_BASE_SOBRE_CAMARA. Campos: cx, cy (centro de la copa), tx, ty (tronco, corregido si hacía
    falta), r_dato (radio medido), r (radio final), zc (altura final del centro de la copa), tronco_d (Ø
    final), subida_por (cámara que obligó a subir la copa, o None).
    """
    datos = json.loads(RUTA_ARBOLES.read_text(encoding="utf-8"))
    movidos = {int(k): v for k, v in datos["troncos_movidos"].items()}
    rng = random.Random(SEMILLA)
    rmin = min(a[2] for a in datos["arboles"])
    rmax = max(a[2] for a in datos["arboles"])
    d0, d1 = TRONCO_DIAMETRO
    out = []
    for i, (x, y, r) in enumerate(datos["arboles"]):
        tx, ty = movidos.get(i, (x, y))
        color = rng.randrange(len(COLORES_COPA))
        escala = 1 + rng.uniform(-VARIACION_ESCALA, VARIACION_ESCALA)
        radio = r * escala
        zc = z_copa(radio)
        cam = camara_cercana(x, y, zc, radio)
        if cam:
            zc = max(zc, COPA_BASE_SOBRE_CAMARA + radio)
        out.append(dict(
            id=i + 1, nombre=f"Arbol_{i + 1:03d}", cx=x, cy=y, tx=tx, ty=ty, r_dato=r, escala=escala,
            r=radio, zc=zc, tronco_d=(d0 + (d1 - d0) * (r - rmin) / (rmax - rmin)) * escala,
            color=color, tronco_movido=i in movidos, subida_por=cam,
        ))
    return out


def problemas_troncos(lote, arbs=None):
    """Troncos dentro del lote, dentro de la caseta o a menos de 150 cm de un poste (debería ser [])."""
    lx, ly = lote
    malos = []
    for a in arbs or arboles():
        x, y = a["tx"], a["ty"]
        if 0 <= x <= lx and 0 <= y <= ly:
            malos.append((a["nombre"], "lote"))
        if CASETA["x0"] <= x <= CASETA["x1"] and CASETA["y0"] <= y <= CASETA["y1"]:
            malos.append((a["nombre"], "caseta"))
        for p in POSTES:
            if math.hypot(x - p["x"], y - p["y"]) < 150:
                malos.append((a["nombre"], p["poste"]))
    return malos


def relleno(n_max=900, paso=650, holgura=300, alcance=10000):
    """Árboles de relleno fuera del área con datos, hasta `alcance` cm del centro del lote (semilla fija).

    Grilla con jitter: posiciones en un anillo entre la caja de los árboles medidos (+holgura) y un
    cuadrado de 2·alcance centrado en el lote. Devuelve [(x, y, r, color), ...].
    """
    datos = json.loads(RUTA_ARBOLES.read_text(encoding="utf-8"))["arboles"]
    x0 = min(a[0] - a[2] for a in datos) - holgura
    x1 = max(a[0] + a[2] for a in datos) + holgura
    y0 = min(a[1] - a[2] for a in datos) - holgura
    y1 = max(a[1] + a[2] for a in datos) + holgura
    cx, cy = CENTRO_LOTE[:2]
    rng = random.Random(SEMILLA + 1)
    out = []
    n = int(alcance / paso)
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            x = cx + i * paso + rng.uniform(-0.4, 0.4) * paso
            y = cy + j * paso + rng.uniform(-0.4, 0.4) * paso
            if x0 <= x <= x1 and y0 <= y <= y1:
                continue
            out.append((x, y, rng.uniform(220, 380), rng.randrange(len(COLORES_COPA))))
    rng.shuffle(out)
    return out[:n_max]


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from layout_parqueadero import build_layout
    arbs = arboles()
    print(len(arbs), "arboles;", sum(a["tronco_movido"] for a in arbs), "troncos movidos")
    print("problemas de troncos:", problemas_troncos(build_layout()["lote"], arbs))
    lote_x, lote_y = build_layout()["lote"]
    sobre_lote = [a["nombre"] for a in arbs if a["cx"] + a["r_dato"] > 0 and a["cx"] - a["r_dato"] < lote_x
                  and a["cy"] + a["r_dato"] > 0 and a["cy"] - a["r_dato"] < lote_y]
    print("copas que se meten sobre el lote:", len(sobre_lote))
    print(f"base de copa mas baja: {min(a['zc'] - a['r'] for a in arbs):.1f} cm; "
          f"arbol mas alto: {max(a['zc'] + a['r'] for a in arbs):.1f} cm; "
          f"alturas subidas por la regla de 3 m: {sum(a['zc'] > 450 + 0.6 * a['r'] + 1e-9 and not a['subida_por'] for a in arbs)}")
    subidas = [a for a in arbs if a["subida_por"]]
    print(f"copas subidas sobre las camaras: {len(subidas)}")
    for a in subidas:
        print(f"  {a['nombre']} ({a['subida_por'][-1]}): r={a['r']:.0f}, centro {450 + 0.6 * a['r']:.0f} -> {a['zc']:.0f} cm, "
              f"arbol de {(a['zc'] + a['r']) / 100:.1f} m")
    print("relleno:", len(relleno()), "arboles")
    print("caseta:", CASETA["x1"] - CASETA["x0"], "x", CASETA["y1"] - CASETA["y0"], "x", CASETA["alto"])
