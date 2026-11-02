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
PROB_COLOR_FABRICA = 0.3      # motos que conservan el color de su modelo; las demás se repintan con COLORES_MOTO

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
# Desorden (Camilo, 2026-11-01): no todas las motos quedan bien parqueadas. Por escena, una fracción de las motos en
# puesto queda mal puesta (torcida, salida hacia el pasillo o montada sobre la línea) y hay unas pocas fuera de los
# puestos: parqueadas en mitad de un pasillo, andando con su piloto por la derecha, o empujadas a mano.
MAL_PUESTAS = (0.03, 0.10)    # fracción de las motos en puesto
EN_PASILLO = (0, 4)           # parqueadas en mitad de un pasillo o de la franja oeste
CIRCULANDO = (0, 3)           # andando, con piloto
EMPUJADAS = (0, 1)            # a mano, con la persona al lado
INTENTOS_DESORDEN = 40
SEPARACION = 5.0              # cm libres entre motos
CARRIL = 52.0                 # cm del centro del pasillo al eje de cada carril
X_FRANJA_OESTE = 107.0        # centro de la franja oeste (0 a 215 cm)
ENTRADA_X = (-1250.0, -60.0)  # tramo del ramal de entrada donde pueden aparecer motos andando
# Actores que pueden salir de su puesto: su stencil es único ((id - 1) % 255 + 1 se repite de 256 en adelante), así que
# no se confunden con otra moto aunque queden en cualquier parte del lote.
ACTORES_LIBRES = range(86, 256)
# Una moto parqueada queda recostada sobre la pata lateral, que siempre va a su izquierda. Las que se mueven van
# derechas, y también las que alguien sostiene (personas.enderezar_motos) o las que están en el soporte central, que es
# lo normal en un scooter.
INCLINACION = (7.0, 12.0)     # grados
PROB_SOPORTE_CENTRAL = {"scooter": 0.5}
PROB_SOPORTE_CENTRAL_RESTO = 0.05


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


def separados(a, b):
    """SAT: True si los polígonos convexos a y b no se solapan (tocarse no cuenta)."""
    for poly in (a, b):
        for i in range(len(poly)):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % len(poly)]
            nx, ny = y2 - y1, x1 - x2
            pa = [nx * x + ny * y for x, y in a]
            pb = [nx * x + ny * y for x, y in b]
            if max(pa) <= min(pb) + 1e-6 or max(pb) <= min(pa) + 1e-6:
                return True
    return False


def poligono_moto(info, x, y, yaw, margen=0.0, baja=False):
    """Esquinas en planta de una moto (caja completa o, con baja, solo la huella) con un margen alrededor."""
    completa, abajo = cajas_locales(info)
    (x0, y0), (x1, y1) = abajo if baja else completa
    return huella(((x0 - margen, y0 - margen), (x1 + margen, y1 + margen)), x, y, yaw + info["yaw_malla"])


def libre(poly, otros):
    """True si `poly` no toca ninguno de los polígonos `otros`."""
    cx, cy = poly[0]
    return all(math.dist((cx, cy), q[0]) > 500 or separados(poly, q) for q in otros)


def bandas_pasillo(puestos):
    """Bandas libres (y0, y1) entre las filas de puestos: los pasillos Este-Oeste."""
    filas = sorted({(p["rect"][1], p["rect"][3]) for p in puestos})
    return [(a[1], b[0]) for a, b in zip(filas, filas[1:]) if b[0] - a[1] > 100]


def inclinar(rng, motos):
    """Grados de inclinación sobre la pata lateral de cada moto (0 = derecha)."""
    for m in motos:
        if m["estado"] in ("circulando", "empujada"):
            m["inclinacion"] = 0.0
            continue
        tipo = MODELOS.get(m["modelo"], {}).get("tipo")
        central = rng.random() < PROB_SOPORTE_CENTRAL.get(tipo, PROB_SOPORTE_CENTRAL_RESTO)
        m["inclinacion"] = 0.0 if central else round(rng.uniform(*INCLINACION), 2)


def poner_torcida(rng, p):
    """Una forma de quedar mal puesta en su puesto: (tipo, a lo largo, a lo ancho, giro extra)."""
    tipo = rng.choice(("torcida", "torcida", "afuera", "sobre_linea"))
    signo = rng.choice((-1, 1))
    if tipo == "torcida":
        return tipo, rng.uniform(-15, 15), rng.uniform(-20, 20), signo * rng.uniform(12, 32)
    if tipo == "afuera":        # hacia el pasillo: el puesto mira hacia su tope
        return tipo, -rng.uniform(35, 115), rng.uniform(-12, 12), signo * rng.uniform(0, 14)
    return tipo, rng.uniform(-10, 10), signo * rng.uniform(30, 50), rng.uniform(-10, 10)


def lugar_en_pasillo(rng, bandas, lx, ly):
    """Sitio al azar en mitad de un pasillo o de la franja oeste: (x, y, yaw)."""
    if rng.random() < 0.25:     # franja oeste, entre las dos filas sencillas
        yaw = rng.choice((90, -90)) + rng.uniform(-30, 30)
        return X_FRANJA_OESTE + rng.uniform(-45, 45), rng.uniform(bandas[0][0], bandas[-1][1]), yaw
    y0, y1 = rng.choice(bandas)
    forma = rng.random()
    yaw = rng.choice((0, 180)) + (rng.uniform(-25, 25) if forma < 0.7 else rng.uniform(-70, 70))
    return rng.uniform(280, lx - 150), (y0 + y1) / 2 + rng.uniform(-45, 45), yaw


def lugar_en_carril(rng, bandas, lx, ly, y_entrada, carril_ramal):
    """Sitio en un carril, circulando siempre por la derecha: (x, y, yaw)."""
    r = rng.random()
    if r < 0.15:                # por el ramal de entrada, entrando o saliendo
        este = rng.random() < 0.5
        y = y_entrada + (carril_ramal if este else -carril_ramal) + rng.uniform(-30, 30)
        return rng.uniform(*ENTRADA_X), y, (0 if este else 180) + rng.uniform(-4, 4)
    if r < 0.35:                # franja oeste: hacia el Sur la derecha es el Oeste
        sur = rng.random() < 0.5
        x = X_FRANJA_OESTE + (-CARRIL if sur else CARRIL)
        return x, rng.uniform(bandas[0][0], bandas[-1][1]), (90 if sur else -90) + rng.uniform(-4, 4)
    y0, y1 = rng.choice(bandas)  # pasillo: hacia el Este la derecha es el Sur
    este = rng.random() < 0.5
    y = (y0 + y1) / 2 + (CARRIL if este else -CARRIL)
    return rng.uniform(280, lx - 180), y, (0 if este else 180) + rng.uniform(-4, 4)


def color_moto(rng):
    """Nombre del color de la pintura, o None si la moto conserva el de su modelo."""
    if rng.random() < PROB_COLOR_FABRICA:
        return None
    nombres, pesos = zip(*((k, v[1]) for k, v in COLORES_MOTO.items()))
    return rng.choices(nombres, weights=pesos)[0]


def agregar_desorden(rng, motos, puestos, catalogo, nombres_modelo, pesos_modelo, lote, topes, y_entrada, carril_ramal):
    """Tuerce algunas motos en su puesto y agrega las que quedan fuera de los puestos. Modifica `motos`."""
    lx, ly = lote
    por_id = {p["id"]: p for p in puestos}
    bandas = bandas_pasillo(puestos)
    polys = {m["id"]: poligono_moto(catalogo[m["modelo"]], m["x"], m["y"], m["yaw"], SEPARACION / 2) for m in motos}
    bajos_topes = [[(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])] for r in topes]

    # Mal puestas: se prueba hasta que no choque con la vecina ni con el tope.
    objetivo = round(rng.uniform(*MAL_PUESTAS) * len(motos))
    for m in rng.sample(motos, min(objetivo, len(motos))):
        info = catalogo[m["modelo"]]
        p = por_id[m["id"]]
        c, s = math.cos(math.radians(p["yaw"])), math.sin(math.radians(p["yaw"]))
        otros = [q for k, q in polys.items() if k != m["id"]]
        for _ in range(INTENTOS_DESORDEN):
            tipo, da, db, dyaw = poner_torcida(rng, p)
            x, y = p["cx"] + da * c - db * s, p["cy"] + da * s + db * c
            yaw = m["yaw"] + dyaw
            poly = poligono_moto(info, x, y, yaw, SEPARACION / 2)
            if libre(poly, otros) and libre(poligono_moto(info, x, y, yaw, 2.0, baja=True), bajos_topes):
                m.update(x=round(x, 3), y=round(y, 3), yaw=round((yaw + 180) % 360 - 180, 3), estado="mal_puesta", desorden=tipo)
                polys[m["id"]] = poly
                break

    # Fuera de los puestos: se usan actores sin moto; si faltan, se vacía algún puesto.
    usados = {m["id"] for m in motos}
    libres = [i for i in ACTORES_LIBRES if i not in usados]
    rng.shuffle(libres)
    candidatas = [m for m in motos if m["id"] in ACTORES_LIBRES and m["estado"] == "puesto"]
    rng.shuffle(candidatas)
    pedidos = (["pasillo"] * rng.randint(*EN_PASILLO) + ["circulando"] * rng.randint(*CIRCULANDO)
               + ["empujada"] * rng.randint(*EMPUJADAS))
    for estado in pedidos:
        if libres:
            ident = libres.pop()
        elif candidatas:
            quitada = candidatas.pop()
            motos.remove(quitada)
            polys.pop(quitada["id"])
            ident = quitada["id"]
        else:
            break
        modelo = rng.choices(nombres_modelo, weights=pesos_modelo)[0]
        info = catalogo[modelo]
        color = color_moto(rng)
        for _ in range(INTENTOS_DESORDEN):
            if estado == "pasillo":
                x, y, yaw = lugar_en_pasillo(rng, bandas, lx, ly)
            else:
                x, y, yaw = lugar_en_carril(rng, bandas, lx, ly, y_entrada, carril_ramal)
            poly = poligono_moto(info, x, y, yaw, 15.0 if estado != "pasillo" else SEPARACION / 2)
            if libre(poly, list(polys.values())):
                motos.append(dict(id=ident, puesto=f"Puesto_{ident:03d}", modelo=modelo, x=round(x, 3), y=round(y, 3),
                                  yaw=round((yaw + 180) % 360 - 180, 3), invertida=False, color=color, estado=estado))
                polys[ident] = poly
                break
    motos.sort(key=lambda m: m["id"])


def plan_escena(semilla, ocupacion=None, puestos=None, catalogo=None):
    """Plan determinista de una escena. Devuelve {semilla, ocupacion, frac_invertidas, desorden, motos: [...]}.

    Cada moto: id (el número de su actor; en puesto, también el del puesto), puesto, modelo, x, y (centro de su caja),
    yaw (hacia donde mira el frente, en grados), inclinacion (sobre la pata lateral, en grados), invertida, color
    (nombre en COLORES_MOTO; None = el de su modelo) y estado: puesto, mal_puesta (y desorden: torcida, afuera o
    sobre_linea), pasillo, circulando o empujada. Los puestos vacíos no aparecen.
    """
    from layout_parqueadero import L, W, build_layout
    from entorno_parqueadero import CARRIL_RAMAL, ENTRADA
    layout = build_layout()
    puestos = puestos or layout["puestos"]
    catalogo = catalogo or modelos()
    nombres_modelo = sorted(catalogo)
    pesos_modelo = [catalogo[k]["peso"] for k in nombres_modelo]
    rng = random.Random(semilla)
    ocup = ocupacion_aleatoria(rng) if ocupacion is None else float(ocupacion)
    frac_inv = rng.uniform(*INVERTIDAS)
    n = round(ocup * len(puestos))
    elegidos = sorted(rng.sample(range(len(puestos)), n))
    invertidas = set(rng.sample(elegidos, round(frac_inv * n)))
    motos = []
    for idx in elegidos:
        p = puestos[idx]
        invertida = idx in invertidas
        modelo = rng.choices(nombres_modelo, weights=pesos_modelo)[0]
        info = catalogo[modelo]
        color = color_moto(rng)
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
                          yaw=round((yaw + 180) % 360 - 180, 3), invertida=invertida, color=color, estado="puesto"))
    agregar_desorden(rng, motos, puestos, catalogo, nombres_modelo, pesos_modelo, layout["lote"], layout["topes"],
                     (ENTRADA["y0"] + ENTRADA["y1"]) / 2, CARRIL_RAMAL)
    inclinar(rng, motos)
    desorden = {}
    for m in motos:
        if m["estado"] != "puesto":
            desorden[m["estado"]] = desorden.get(m["estado"], 0) + 1
    return dict(semilla=semilla, ocupacion=round(ocup, 4), frac_invertidas=round(frac_inv, 4), desorden=desorden, motos=motos)
