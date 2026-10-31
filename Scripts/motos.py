"""Motos (sección 6 de docs/ESPECIFICACION_PARQUEADERO_UNREAL.md): mesh, colores y plan aleatorio por escena.

Un plan de escena es determinista dado (semilla, ocupación): qué puestos tienen moto, con qué ruido de
posición y giro, cuáles van al revés y de qué color. Se calcula aquí, sin el editor; poblar_motos.py lo
aplica al nivel y verificar_motos.py lo compara con lo que hay en el editor.

Para cambiar el placeholder por un modelo real: importar el mesh, poner su ruta en MALLA_MOTO (y
YAW_MALLA / SLOT_COLOR si hace falta) y ejecutar generar_motos.py --solo-malla. La colocación usa la caja
del mesh medida en el editor (datos/moto_malla.json), así que no depende de dónde tenga el pivote.
"""
import json
import math
import random
from pathlib import Path

RAIZ = Path(__file__).resolve().parent

# --- Mesh -------------------------------------------------------------------------------------
MALLA_MOTO = "/Game/Motos/SM_Moto_Placeholder"
YAW_MALLA = 0.0           # giro extra si el frente del mesh no apunta a +X local
SLOT_COLOR = None         # índice del material que se recolorea; None = el que detecta generar_motos.py
RUTA_INFO_MALLA = RAIZ / "datos" / "moto_malla.json"

# Placeholder ≈ 200 x 75 x 110 cm, frente en +X, apoyado en Z = 0 (piezas: (nombre, malla, centro, tamaño, giro roll)).
PIEZAS_PLACEHOLDER = [
    ("Rueda_Trasera", "cilindro", (-70, 0, 30), (60, 60, 12), 90),
    ("Rueda_Delantera", "cilindro", (70, 0, 30), (60, 60, 12), 90),
    ("Cuerpo", "cubo", (-5, 0, 70), (130, 35, 45), 0),
    ("Horquilla", "cubo", (62, 0, 68), (8, 8, 76), 0),
    ("Manubrio", "cubo", (58, 0, 107), (8, 75, 6), 0),
]

# --- Colores (nombre: (sRGB, peso)) -----------------------------------------------------------
COLORES_MOTO = {
    "negro": ("#1C1C1C", 0.30),
    "rojo": ("#B01E23", 0.15),
    "azul": ("#1F4E9E", 0.15),
    "blanco": ("#E9E9E9", 0.12),
    "gris": ("#6B6E73", 0.10),
    "plateado": ("#A9ADB3", 0.08),
    "naranja": ("#E0601B", 0.05),
    "verde": ("#2E6B3A", 0.05),
}
COLOR_PIEZAS = "#151515"      # ruedas, horquilla y manubrio del placeholder

# --- Aleatorización por escena ----------------------------------------------------------------
RUIDO_POS = 5.0               # cm, en el marco del puesto (a lo largo y a lo ancho)
RUIDO_YAW = 5.0               # grados
INVERTIDAS = (0.10, 0.15)     # fracción de motos en sentido inverso, sorteada por escena
OCUPACION_MEZCLA = [          # (peso, mínimo, máximo): incluye parqueaderos casi vacíos y casi llenos
    (0.2, 0.00, 0.15),
    (0.6, 0.15, 0.85),
    (0.2, 0.85, 1.00),
]
HOLGURA_LINEA = 5.0           # la huella de la moto puede invadir hasta media línea (5 cm), nunca cruzarla
INTENTOS_RUIDO = 50


def info_malla():
    """Caja local del mesh medida en el editor (min/max en cm, con el frente en +X) y slot de color."""
    return json.loads(RUTA_INFO_MALLA.read_text(encoding="utf-8"))


def ocupacion_aleatoria(rng):
    r = rng.random()
    for peso, a, b in OCUPACION_MEZCLA:
        if r < peso:
            return rng.uniform(a, b)
        r -= peso
    return rng.uniform(*OCUPACION_MEZCLA[-1][1:])


def huella(caja, x, y, yaw):
    """Esquinas en planta de la caja del mesh colocada con su centro en (x, y) y giro yaw."""
    (x0, y0), (x1, y1) = caja
    hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return [(x + a * c - b * s, y + a * s + b * c) for a, b in ((hx, hy), (-hx, hy), (-hx, -hy), (hx, -hy))]


def dentro_del_puesto(esquinas, puesto, ancho, largo, holgura=HOLGURA_LINEA):
    """True si todas las esquinas quedan en el puesto ampliado `holgura` (marco del puesto: X a lo largo)."""
    c, s = math.cos(math.radians(puesto["yaw"])), math.sin(math.radians(puesto["yaw"]))
    for px, py in esquinas:
        dx, dy = px - puesto["cx"], py - puesto["cy"]
        a, b = dx * c + dy * s, -dx * s + dy * c
        if abs(a) > largo / 2 + holgura + 1e-6 or abs(b) > ancho / 2 + holgura + 1e-6:
            return False
    return True


def plan_escena(semilla, ocupacion=None, puestos=None, caja=None):
    """Plan determinista de una escena. Devuelve {semilla, ocupacion, frac_invertidas, motos: [...]}.

    Cada moto: id (= número de puesto), puesto, x, y (centro de la huella), yaw (final, en grados),
    invertida, color. Los puestos vacíos no aparecen.
    """
    from layout_parqueadero import L, W, build_layout
    puestos = puestos or build_layout()["puestos"]
    if caja is None:
        info = info_malla()
        caja = ((info["min"][0], info["min"][1]), (info["max"][0], info["max"][1]))
    rng = random.Random(semilla)
    ocup = ocupacion_aleatoria(rng) if ocupacion is None else float(ocupacion)
    frac_inv = rng.uniform(*INVERTIDAS)
    n = round(ocup * len(puestos))
    elegidos = sorted(rng.sample(range(len(puestos)), n))
    invertidas = set(rng.sample(elegidos, round(frac_inv * n)))
    nombres, pesos = zip(*((k, v[1]) for k, v in COLORES_MOTO.items()))
    motos = []
    for idx in elegidos:
        p = puestos[idx]
        invertida = idx in invertidas
        color = rng.choices(nombres, weights=pesos)[0]
        c, s = math.cos(math.radians(p["yaw"])), math.sin(math.radians(p["yaw"]))
        for _ in range(INTENTOS_RUIDO):
            da, db = rng.uniform(-RUIDO_POS, RUIDO_POS), rng.uniform(-RUIDO_POS, RUIDO_POS)
            dyaw = rng.uniform(-RUIDO_YAW, RUIDO_YAW)
            x, y = p["cx"] + da * c - db * s, p["cy"] + da * s + db * c
            yaw = p["yaw"] + (180.0 if invertida else 0.0) + dyaw
            if dentro_del_puesto(huella(caja, x, y, yaw), p, W, L):
                break
        else:
            x, y, yaw = p["cx"], p["cy"], p["yaw"] + (180.0 if invertida else 0.0)
        motos.append(dict(id=p["id"], puesto=f"Puesto_{p['id']:03d}", x=round(x, 3), y=round(y, 3),
                          yaw=round((yaw + 180) % 360 - 180, 3), invertida=invertida, color=color))
    return dict(semilla=semilla, ocupacion=round(ocup, 4), frac_invertidas=round(frac_inv, 4), motos=motos)
