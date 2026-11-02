"""Personas por escena: quién hay, dónde y haciendo qué. Plan determinista por semilla, sin el editor.

Camilo (2026-11-01): "personas bajándose de sus motos, caminando [...] lo más realista posible". Las personas no se
anotan (el detector es solo de motos): sirven para que el modelo aprenda que una persona no es una moto y para tapar
motos como en la realidad. La máscara ya cuenta lo que tapan como parte oculta de la moto.

Actividades:
- montado: el piloto de cada moto que circula, y algunos en motos de un puesto (a punto de salir).
- empujando: al lado izquierdo de cada moto empujada.
- horcajadas, bajandose, sentado_lado: sobre una moto de un puesto (junto a ella debe haber sitio).
- de_pie: junto a una moto, en parejas conversando en un pasillo, o el vigilante frente a la caseta.
- caminando: por los pasillos, la franja oeste o la entrada.
"""
import json
import math
import random
from pathlib import Path

from entorno_parqueadero import CASETA, ENTRADA
from layout_parqueadero import build_layout
from motos import X_FRANJA_OESTE, bandas_pasillo, libre, modelos, plan_escena, poligono_moto

RUTA_MALLAS = Path(__file__).resolve().parent / "datos" / "personas_mallas.json"
POOL = 16                       # actores Persona_##
MEZCLA = [(0.2, 0, 1), (0.6, 2, 6), (0.2, 7, 12)]   # (peso, mínimo, máximo) de personas a pie o en motos paradas
PROB_VIGILANTE = 0.5
PESOS = {"caminando": 4.0, "de_pie_moto": 1.5, "pareja": 1.5, "montado_parado": 0.8, "horcajadas": 1.0,
         "bajandose": 1.6, "sentado_lado": 0.8}
ASIENTO_NOMINAL = 82            # cm: la altura de asiento de las poses (personas_mallas.ASIENTO_Z)
ASIENTO = {                     # cm, medido en cada modelo (perfil de alturas de las mallas)
    "pulsar_135_ls": 88, "akt_tt_ds_200_repainted": 91, "125cc_naked_motorcycle": 78, "yamaha_dt_125_repainted": 84,
    "honda_nxr_bros_2003": 88, "moped_derbi_ds-50_scooter": 78, "stickersd_scooter": 83, "yamaha_yzf-r3_2017": 80,
    "motorbike_with_decals_and_windshield": 88, "moto": 87, "delivery_electric_scooter": 78,
}
FRACCION_ASIENTO = -0.14        # el piloto va a esa fracción del largo por detrás del centro de la moto
RADIO_PIE = 22.0                # cm, para no atravesar motos ni a otras personas
EMPUJE = (6.0, 44.0)            # (adelante, a la izquierda) de la persona respecto del centro de la moto
SOSTIENEN_MOTO = {"montado", "horcajadas", "bajandose", "sentado_lado"}    # con estas, la moto no va sobre la pata


def mallas():
    """{actividad: [pose, ...]} con las mallas horneadas."""
    datos = json.loads(RUTA_MALLAS.read_text(encoding="utf-8"))
    out = {}
    for nombre, d in sorted(datos.items()):
        out.setdefault(d["actividad"], []).append(nombre)
    return out


def en_moto(m, adelante, izquierda):
    """Punto del mundo a `adelante` e `izquierda` cm del centro de la moto (la izquierda de Unreal es -Y con yaw 0)."""
    c, s = math.cos(math.radians(m["yaw"])), math.sin(math.radians(m["yaw"]))
    return m["x"] + adelante * c + izquierda * s, m["y"] + adelante * s - izquierda * c


def cuadro(x, y, r=RADIO_PIE):
    return [(x + r, y + r), (x - r, y + r), (x - r, y - r), (x + r, y - r)]


def plan_completo(semilla, ocupacion=None, catalogo=None):
    """(escena, personas) de una semilla: quien está encima de una moto la sostiene derecha."""
    catalogo = catalogo or modelos()
    escena = plan_escena(semilla, ocupacion, catalogo=catalogo)
    gente = plan_personas(semilla, escena, catalogo)
    sostenidas = {g["moto"] for g in gente if g["actividad"] in SOSTIENEN_MOTO}
    for m in escena["motos"]:
        if m["id"] in sostenidas:
            m["inclinacion"] = 0.0
    return escena, gente


def plan_personas(semilla, escena, catalogo=None):
    """Lista de personas [{actor, malla, actividad, x, y, z, yaw, moto}]; moto = id de la moto con la que está."""
    catalogo = catalogo or modelos()
    rng = random.Random(f"personas-{semilla}")
    poses = mallas()
    layout = build_layout()
    lx, ly = layout["lote"]
    bandas = bandas_pasillo(layout["puestos"])
    motos = escena["motos"]
    polys = [poligono_moto(catalogo[m["modelo"]], m["x"], m["y"], m["yaw"], 3.0, baja=True) for m in motos]
    pies = []                    # cuadros de las personas ya puestas
    gente = []
    usadas = set()

    def malla(actividad):
        """Una malla de esa actividad, sin repetir mientras se pueda."""
        opciones = [p for p in poses[actividad] if p not in usadas] or poses[actividad]
        p = rng.choice(opciones)
        usadas.add(p)
        return p

    def poner(actividad, x, y, yaw, z=0.0, moto=None, nombre=None):
        gente.append(dict(actor=len(gente) + 1, malla=nombre or malla(actividad), actividad=actividad, x=round(x, 2),
                          y=round(y, 2), z=round(z, 2), yaw=round((yaw + 180) % 360 - 180, 2), moto=moto))
        pies.append(cuadro(x, y))

    def sitio_libre(x, y, ignorar=None):
        q = cuadro(x, y)
        otros = [p for p, m in zip(polys, motos) if m["id"] != ignorar]
        return libre(q, otros) and libre(q, pies)

    def sobre_moto(m, actividad, yaw_extra=0.0):
        info = catalogo[m["modelo"]]
        largo = info["max"][0] - info["min"][0]
        x, y = en_moto(m, FRACCION_ASIENTO * largo, 0.0)
        z = ASIENTO.get(m["modelo"], ASIENTO_NOMINAL) - ASIENTO_NOMINAL
        poner(actividad, x, y, m["yaw"] + yaw_extra, z, m["id"])

    # Quien va con una moto que se mueve no es opcional.
    for m in motos:
        if m["estado"] == "circulando" and len(gente) < POOL:
            sobre_moto(m, "montado")
        elif m["estado"] == "empujada" and len(gente) < POOL:
            x, y = en_moto(m, *EMPUJE)
            poner("empujando", x, y, m["yaw"], 0.0, m["id"])

    if rng.random() < PROB_VIGILANTE:
        c = CASETA
        x, y = rng.uniform(c["x1"] + 25, c["x1"] + 45), rng.uniform(c["y0"], c["y1"])
        poner("de_pie", x, y, rng.uniform(-40, 40))

    # El resto.
    r = rng.random()
    for peso, a, b in MEZCLA:
        if r < peso:
            n = rng.randint(a, b)
            break
        r -= peso
    else:
        n = MEZCLA[-1][1]
    paradas = [m for m in motos if m["estado"] in ("puesto", "mal_puesta")]
    rng.shuffle(paradas)
    tipos, pesos = zip(*PESOS.items())
    atendidas = {g["moto"] for g in gente}
    for _ in range(n * 3):
        if n <= 0 or len(gente) >= POOL:
            break
        tipo = rng.choices(tipos, pesos)[0]
        if tipo == "caminando":
            if rng.random() < 0.2:
                x, y, yaw = X_FRANJA_OESTE + rng.uniform(-60, 60), rng.uniform(bandas[0][0], bandas[-1][1]), rng.choice((90, -90))
            elif rng.random() < 0.1:
                x, y = rng.uniform(-1200, -50), rng.uniform(ENTRADA["y0"] + 40, ENTRADA["y1"] - 40)
                yaw = rng.choice((0, 180))
            else:
                y0, y1 = rng.choice(bandas)
                x, y, yaw = rng.uniform(100, lx - 120), rng.uniform(y0 + 25, y1 - 25), rng.choice((0, 180))
            yaw += rng.uniform(-14, 14)
            if sitio_libre(x, y):
                poner("caminando", x, y, yaw)
                n -= 1
        elif tipo == "pareja":
            y0, y1 = rng.choice(bandas)
            x, y, giro = rng.uniform(150, lx - 180), rng.uniform(y0 + 40, y1 - 40), rng.uniform(0, 360)
            dx, dy = 48 * math.cos(math.radians(giro)), 48 * math.sin(math.radians(giro))
            if sitio_libre(x + dx, y + dy) and sitio_libre(x - dx, y - dy) and len(gente) + 2 <= POOL:
                poner("de_pie", x + dx, y + dy, giro + 180 + rng.uniform(-20, 20))
                poner("de_pie", x - dx, y - dy, giro + rng.uniform(-20, 20))
                n -= 2
        elif paradas:
            m = paradas.pop()
            if m["id"] in atendidas:
                continue
            info = catalogo[m["modelo"]]
            largo = info["max"][0] - info["min"][0]
            lado = en_moto(m, FRACCION_ASIENTO * largo, 46.0)    # por la izquierda se sube y se baja
            if tipo == "de_pie_moto":
                izq = rng.choice((1, -1)) * rng.uniform(58, 72)
                x, y = en_moto(m, rng.uniform(-40, 30), izq)
                if sitio_libre(x, y):
                    poner("de_pie", x, y, m["yaw"] + (90 if izq > 0 else -90) + rng.uniform(-30, 30), 0.0, m["id"])
                    atendidas.add(m["id"])
                    n -= 1
            elif tipo == "montado_parado":
                sobre_moto(m, "montado")
                atendidas.add(m["id"])
                n -= 1
            elif tipo == "horcajadas":
                sobre_moto(m, "horcajadas")
                atendidas.add(m["id"])
                n -= 1
            elif sitio_libre(*lado, ignorar=m["id"]):      # bajandose y sentado_lado necesitan sitio a la izquierda
                sobre_moto(m, tipo, -90.0 if tipo == "sentado_lado" else 0.0)
                atendidas.add(m["id"])
                n -= 1
    return gente
