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

# --- Modelos reales (Sketchfab; ver docs/CREDITOS.md) ------------------------------------------
# carpeta en Recursos/motos: nombre, largo real (cm) al que se normaliza, peso relativo en las escenas,
# tipo y yaw_malla (giro para que el frente quede en +X; se fija mirando docs/capturas/motos_orientacion.png).
MODELOS = {
    "akt_tt_ds_200_repainted": dict(nombre="AKT TT DS 200", largo=210, peso=3.0, tipo="doble propósito"),
    "pulsar_135_ls": dict(nombre="Bajaj Pulsar 135 LS", largo=199, peso=3.0, tipo="calle"),
    "125cc_naked_motorcycle": dict(nombre="Naked 125cc", largo=200, peso=3.0, tipo="calle"),
    "yamaha_dt_125_repainted": dict(nombre="Yamaha DT 125", largo=210, peso=2.0, tipo="trail"),
    "honda_nxr_bros_2003": dict(nombre="Honda NXR Bros", largo=210, peso=2.0, tipo="trail"),
    "moped_derbi_ds-50_scooter": dict(nombre="Derbi DS-50", largo=170, peso=1.0, tipo="scooter"),
    "stickersd_scooter": dict(nombre="Scooter con stickers", largo=180, peso=1.5, tipo="scooter"),
    "delivery_electric_scooter": dict(nombre="Scooter eléctrico de domicilios", largo=185, peso=1.5, tipo="scooter"),
    "yamaha_yzf-r3_2017": dict(nombre="Yamaha YZF-R3", largo=209, peso=1.0, tipo="deportiva"),
    "moto": dict(nombre="MOTO", largo=200, peso=1.0, tipo="calle"),
    "motorbike_with_decals_and_windshield": dict(nombre="Motorbike with decals and windshield", largo=205, peso=1.0,
                                                 tipo="calle"),
}
YAW_MODELO = {    # carpeta -> giro para dejar el frente en +X (revisado en docs/capturas/motos_orientacion.png)
    "akt_tt_ds_200_repainted": 0.0,
    "125cc_naked_motorcycle": 0.0,
    "stickersd_scooter": 0.0,
    "motorbike_with_decals_and_windshield": 0.0,
    "pulsar_135_ls": 180.0,
    "yamaha_dt_125_repainted": 180.0,
    "honda_nxr_bros_2003": 180.0,
    "moped_derbi_ds-50_scooter": 180.0,
    "yamaha_yzf-r3_2017": 180.0,
    "moto": 180.0,
    "delivery_electric_scooter": 180.0,
}
RUTA_INFO_MODELOS = RAIZ / "datos" / "modelos_moto.json"

# --- Mesh placeholder (se usa si no hay modelos importados) ------------------------------------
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
HOLGURA_LINEA = 5.0           # la huella en el suelo puede invadir hasta media línea (5 cm), nunca cruzarla
HOLGURA_LARGO_CAJA = 10.0     # la caja completa (espejos, manubrio) puede salir 10 cm por delante o por detrás
INTENTOS_RUIDO = 50


def info_malla():
    """Caja local del mesh placeholder medida en el editor (min/max en cm, con el frente en +X) y slot de color."""
    return json.loads(RUTA_INFO_MALLA.read_text(encoding="utf-8"))


def modelos():
    """{carpeta: info} de los modelos que pueden salir en las escenas (con peso > 0).

    Info: malla, min/max (caja completa en el marco del mesh), huella_min/huella_max (parte baja, ≤ 40 cm),
    yaw_malla, peso y recolorable. Si no hay modelos importados, devuelve el placeholder.
    """
    if RUTA_INFO_MODELOS.exists():
        d = json.loads(RUTA_INFO_MODELOS.read_text(encoding="utf-8"))
        out = {k: dict(v, peso=MODELOS[k]["peso"], yaw_malla=YAW_MODELO.get(k, 0.0), recolorable=False)
               for k, v in d.items() if k in MODELOS and MODELOS[k]["peso"] > 0 and "huella_min" in v}
        if out:
            return out
    info = info_malla()
    return {"placeholder": dict(info, nombre="Placeholder", peso=1.0, recolorable=True,
                                huella_min=info["min"][:2], huella_max=info["max"][:2])}


def cajas_locales(info):
    """(caja completa, huella) en planta, relativas al centro de la caja completa, en el marco del mesh."""
    cx = (info["min"][0] + info["max"][0]) / 2
    cy = (info["min"][1] + info["max"][1]) / 2
    completa = ((info["min"][0] - cx, info["min"][1] - cy), (info["max"][0] - cx, info["max"][1] - cy))
    baja = ((info["huella_min"][0] - cx, info["huella_min"][1] - cy), (info["huella_max"][0] - cx, info["huella_max"][1] - cy))
    return completa, baja


def ocupacion_aleatoria(rng):
    r = rng.random()
    for peso, a, b in OCUPACION_MEZCLA:
        if r < peso:
            return rng.uniform(a, b)
        r -= peso
    return rng.uniform(*OCUPACION_MEZCLA[-1][1:])


def huella(caja, x, y, yaw):
    """Esquinas en planta de una caja ((x0, y0), (x1, y1)), dada respecto al centro de la moto, colocada con
    ese centro en (x, y) y girada yaw (el giro total del actor)."""
    (x0, y0), (x1, y1) = caja
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return [(x + a * c - b * s, y + a * s + b * c) for a, b in ((x1, y1), (x0, y1), (x0, y0), (x1, y0))]


def dentro_del_puesto(esquinas, puesto, ancho, largo, holgura=HOLGURA_LINEA, holgura_largo=None):
    """True si todas las esquinas quedan en el puesto ampliado (marco del puesto: X a lo largo)."""
    holgura_largo = holgura if holgura_largo is None else holgura_largo
    c, s = math.cos(math.radians(puesto["yaw"])), math.sin(math.radians(puesto["yaw"]))
    for px, py in esquinas:
        dx, dy = px - puesto["cx"], py - puesto["cy"]
        a, b = dx * c + dy * s, -dx * s + dy * c
        if abs(a) > largo / 2 + holgura_largo + 1e-6 or abs(b) > ancho / 2 + holgura + 1e-6:
            return False
    return True


def cabe(info, x, y, yaw, puesto, ancho, largo):
    """La huella en el suelo no cruza las líneas y la caja completa no invade el puesto vecino."""
    completa, baja = cajas_locales(info)
    giro = yaw + info["yaw_malla"]
    return (dentro_del_puesto(huella(baja, x, y, giro), puesto, ancho, largo)
            and dentro_del_puesto(huella(completa, x, y, giro), puesto, ancho, largo, holgura_largo=HOLGURA_LARGO_CAJA))


def plan_escena(semilla, ocupacion=None, puestos=None, catalogo=None):
    """Plan determinista de una escena. Devuelve {semilla, ocupacion, frac_invertidas, motos: [...]}.

    Cada moto: id (= número de puesto), puesto, modelo, x, y (centro de su caja), yaw (hacia donde mira el
    frente, en grados), invertida, color (solo si el modelo se puede recolorear). Los puestos vacíos no aparecen.
    """
    from layout_parqueadero import L, W, build_layout
    puestos = puestos or build_layout()["puestos"]
    catalogo = catalogo or modelos()
    nombres_modelo = sorted(catalogo)
    pesos_modelo = [catalogo[k]["peso"] for k in nombres_modelo]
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
        modelo = rng.choices(nombres_modelo, weights=pesos_modelo)[0]
        info = catalogo[modelo]
        color = rng.choices(nombres, weights=pesos)[0]
        c, s = math.cos(math.radians(p["yaw"])), math.sin(math.radians(p["yaw"]))
        for _ in range(INTENTOS_RUIDO):
            da, db = rng.uniform(-RUIDO_POS, RUIDO_POS), rng.uniform(-RUIDO_POS, RUIDO_POS)
            dyaw = rng.uniform(-RUIDO_YAW, RUIDO_YAW)
            x, y = p["cx"] + da * c - db * s, p["cy"] + da * s + db * c
            yaw = p["yaw"] + (180.0 if invertida else 0.0) + dyaw
            if cabe(info, x, y, yaw, p, W, L):
                break
        else:
            x, y, yaw = p["cx"], p["cy"], p["yaw"] + (180.0 if invertida else 0.0)
        motos.append(dict(id=p["id"], puesto=f"Puesto_{p['id']:03d}", modelo=modelo, x=round(x, 3), y=round(y, 3),
                          yaw=round((yaw + 180) % 360 - 180, 3), invertida=invertida,
                          color=color if info["recolorable"] else None))
    return dict(semilla=semilla, ocupacion=round(ocup, 4), frac_invertidas=round(frac_inv, 4), motos=motos)
