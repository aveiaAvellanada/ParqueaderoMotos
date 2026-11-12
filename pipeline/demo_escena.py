"""La escena de una ronda de la demostración: el plan que se aplica en Unreal y su verdad. No necesita Unreal.

Un Pedido es lo que eligió el profesor: semilla, hora, clima, ocupación y una lista de cambios a mano sobre el plan de
esa semilla. armar_plan lo convierte en el plan completo. Es determinista: el mismo pedido da la misma escena.
"""
import math
import random
import re
import sys
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
sys.path.insert(0, str(RAIZ / "pipeline"))
from clima import CLIMAS, plan_clima  # noqa: E402
from evaluar_puestos import CERCA_FUERA, EN_PUESTO  # noqa: E402
from generar_hojas import capas_hojas  # noqa: E402
from layout_parqueadero import L, W, build_layout  # noqa: E402
from motos import (ACTORES_LIBRES, INCLINACION, SEPARACION, color_moto, huella, modelos, poligono_moto,  # noqa: E402
                   separados)
from personas import cuadro, plan_completo  # noqa: E402

SEMILLA_INICIAL = 1001          # las semillas 1 a 1000 son el dataset
HORA_MIN, HORA_MAX = "05:30", "22:30"
# (a lo largo, a lo ancho, giro), dentro de los rangos de motos.poner_torcida. El lado multiplica lo ancho y el giro.
COLOCACIONES = {"bien": (0, 0, 0), "torcida": (0, 0, 22), "afuera": (-75, 0, 0), "sobre_linea": (0, 40, 0)}
PASO_TOPE, CORRIDA_TOPE = 5.0, 30.0     # cm que se corre hacia el pasillo una moto que toca su tope
CERCA = 300.0                   # cm: dos motos más lejos que esto no se pueden tocar
HOLGURA_TOPE = 2.0              # cm, la de motos.agregar_desorden
REFERENCIA = (195.0, 65.0)      # cm, largo y ancho de la moto con la que se decide si un puesto quedó invadido
HOLGURA_ANCHO, HOLGURA_LARGO = 5.0, 10.0    # cm, las de motos.cabe
RADIO_REFERENCIA = 450.0        # cm: un polígono más lejos que esto no estorba a la moto de referencia


class ErrorEscena(ValueError):
    """Un pedido que no se puede armar. Su mensaje se muestra en el panel."""


@dataclass
class Pedido:
    semilla: int
    ocupacion: float | None = None
    hora: str | None = None
    clima: str | None = None
    fecha: str | None = None
    cambios: list = field(default_factory=list)


@lru_cache(maxsize=None)
def _layout():
    return build_layout()


def _por_id():
    return {p["id"]: p for p in _layout()["puestos"]}


def _es_numero(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def es_puesto(v):
    return isinstance(v, int) and not isinstance(v, bool) and v in _por_id()


def _validar_cambio(c):
    if not isinstance(c, dict) or c.get("tipo") not in ("poner", "quitar", "pasillo"):
        raise ErrorEscena(f"Cambio desconocido: {c!r}")
    if c["tipo"] == "pasillo":
        x, y = c.get("x"), c.get("y")
        if not (_es_numero(x) and _es_numero(y)):
            raise ErrorEscena("El punto del pasillo no es válido")
        lx, ly = _layout()["lote"]
        if not (0 <= x <= lx and 0 <= y <= ly):
            raise ErrorEscena("Ese punto queda fuera del lote")
        for p in _layout()["puestos"]:
            x0, y0, x1, y1 = p["rect"]
            if x0 <= x <= x1 and y0 <= y <= y1:
                raise ErrorEscena(f"Ese punto queda dentro del puesto {p['id']}, no en un pasillo")
        return
    puesto = c.get("puesto")
    if not es_puesto(puesto):
        raise ErrorEscena(f"El puesto debe ser un número de 1 a {len(_layout()['puestos'])}")
    if c["tipo"] == "poner":
        colocacion = c.get("colocacion")
        if not isinstance(colocacion, str) or colocacion not in COLOCACIONES:
            raise ErrorEscena(f"Colocación desconocida: {colocacion!r}")
        if c.get("lado", 1) not in (-1, 1) or isinstance(c.get("lado", 1), bool):
            raise ErrorEscena("El lado debe ser 1 o -1")


def validar_pedido(pedido):
    """Lanza ErrorEscena si el pedido no se puede armar. No toca Unreal."""
    if isinstance(pedido.semilla, bool) or not isinstance(pedido.semilla, int) or pedido.semilla < SEMILLA_INICIAL:
        raise ErrorEscena(f"La semilla debe ser {SEMILLA_INICIAL} o mayor: las anteriores son el dataset")
    if pedido.hora is not None:
        hora = str(pedido.hora)
        partes = re.fullmatch(r"(\d\d):(\d\d)", hora)
        if not partes or int(partes[2]) > 59 or not HORA_MIN <= hora <= HORA_MAX:
            raise ErrorEscena(f"La hora debe ser HH:MM, entre {HORA_MIN} y {HORA_MAX}")
    if pedido.clima is not None and (not isinstance(pedido.clima, str) or pedido.clima not in CLIMAS):
        raise ErrorEscena(f"Clima desconocido: {pedido.clima!r}")
    if pedido.ocupacion is not None and not (_es_numero(pedido.ocupacion) and 0 <= pedido.ocupacion <= 1):
        raise ErrorEscena("La ocupación debe estar entre 0 y 100 %")
    if pedido.fecha is not None:
        try:
            date.fromisoformat(str(pedido.fecha))
        except ValueError:
            raise ErrorEscena("La fecha debe ser AAAA-MM-DD") from None
    for c in pedido.cambios:
        _validar_cambio(c)


def armado_base(semilla, ocupacion=None, hora=None, clima=None, fecha=None, catalogo=None):
    """Lo mismo que aplica capturar_dataset.py para esa semilla, con hora, clima u ocupación fijados."""
    catalogo = catalogo or modelos()
    escena, gente = plan_completo(semilla, ocupacion, catalogo)
    return dict(semilla=semilla, escena=escena, gente=gente, clima=plan_clima(semilla, hora, clima, fecha),
                hojas=capas_hojas(semilla), avisos=[])


def colocar(puesto, colocacion, lado=1):
    """Dónde queda una moto en el puesto: {x, y, yaw, estado} y desorden si queda mal puesta."""
    da, db, dyaw = COLOCACIONES[colocacion]
    db, dyaw = db * lado, dyaw * lado
    c, s = math.cos(math.radians(puesto["yaw"])), math.sin(math.radians(puesto["yaw"]))
    lugar = dict(x=round(puesto["cx"] + da * c - db * s, 3), y=round(puesto["cy"] + da * s + db * c, 3),
                 yaw=round((puesto["yaw"] + dyaw + 180) % 360 - 180, 3), estado="puesto")
    if colocacion != "bien":
        lugar.update(estado="mal_puesta", desorden=colocacion)
    return lugar


def _moto_nueva(semilla, k, catalogo, ident, lugar):
    """La moto del cambio k: modelo, color e inclinación salen de la semilla y su posición en la lista."""
    rng = random.Random(f"demo-{semilla}-{k}")
    nombres = sorted(catalogo)
    modelo = rng.choices(nombres, weights=[catalogo[n]["peso"] for n in nombres])[0]
    return dict(id=ident, puesto=f"Puesto_{ident:03d}", modelo=modelo, invertida=False, color=color_moto(rng),
                inclinacion=round(rng.uniform(*INCLINACION), 2), **lugar)


def _sacar(a, moto):
    """Quita una moto del plan, con la persona que estaba con ella."""
    a["escena"]["motos"].remove(moto)
    if moto["id"] in a["manuales"]:
        a["manuales"].remove(moto["id"])
    a["gente"] = [g for g in a["gente"] if g["moto"] != moto["id"]]


def _meter(a, moto, catalogo):
    """Agrega una moto al plan, quitando las motos y las personas con las que choca. Una moto bien puesta cabe en su
    puesto sin separación extra, como en plan_escena; el desorden la exige, como en agregar_desorden."""
    info = catalogo[moto["modelo"]]
    margen = 0.0 if moto["estado"] == "puesto" else SEPARACION / 2
    poly = poligono_moto(info, moto["x"], moto["y"], moto["yaw"], margen)
    for otra in list(a["escena"]["motos"]):
        if math.dist((otra["x"], otra["y"]), (moto["x"], moto["y"])) >= CERCA:
            continue
        if not separados(poly, poligono_moto(catalogo[otra["modelo"]], otra["x"], otra["y"], otra["yaw"], margen)):
            _sacar(a, otra)
            a["avisos"].append(f"se quitó la moto del puesto {otra['id']} para que cupiera" if otra["estado"] in EN_PUESTO
                               else "se quitó una moto que estaba fuera de puesto para que cupiera")
    base = poligono_moto(info, moto["x"], moto["y"], moto["yaw"], baja=True)
    a["gente"] = [g for g in a["gente"] if separados(cuadro(g["x"], g["y"]), base)]
    a["escena"]["motos"].append(moto)
    a["manuales"].append(moto["id"])


def _lejos_del_tope(moto, info, puesto):
    """Corre hacia el pasillo una moto cuya huella toca un tope. Si no alcanza, el puesto no la admite."""
    c, s = math.cos(math.radians(puesto["yaw"])), math.sin(math.radians(puesto["yaw"]))
    cerca = [[(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])] for r in _layout()["topes"]
             if abs(r[0] - moto["x"]) < CERCA and abs(r[1] - moto["y"]) < CERCA]
    corrida = 0.0
    while corrida <= CORRIDA_TOPE:
        x, y = moto["x"] - corrida * c, moto["y"] - corrida * s
        poly = poligono_moto(info, x, y, moto["yaw"], HOLGURA_TOPE, baja=True)
        if all(separados(poly, q) for q in cerca):
            return dict(moto, x=round(x, 3), y=round(y, 3))
        corrida += PASO_TOPE
    raise ErrorEscena(f"Esa moto no cabe en el puesto {puesto['id']}: choca con el tope")


def _poner(a, cambio, k, semilla, catalogo):
    puesto = _por_id()[cambio["puesto"]]
    anterior = next((m for m in a["escena"]["motos"] if m["id"] == puesto["id"]), None)
    if anterior:
        _sacar(a, anterior)
        if anterior["estado"] not in EN_PUESTO:
            a["avisos"].append("se quitó una moto que estaba fuera de puesto, para usar su actor")
    moto = _moto_nueva(semilla, k, catalogo, puesto["id"], colocar(puesto, cambio["colocacion"], cambio.get("lado", 1)))
    _meter(a, _lejos_del_tope(moto, catalogo[moto["modelo"]], puesto), catalogo)


def _quitar(a, cambio):
    moto = next((m for m in a["escena"]["motos"] if m["id"] == cambio["puesto"] and m["estado"] in EN_PUESTO), None)
    if moto:
        _sacar(a, moto)
    else:
        a["avisos"].append(f"el puesto {cambio['puesto']} ya estaba vacío")


def _pasillo(a, cambio, k, semilla, catalogo):
    motos = a["escena"]["motos"]
    usados = {m["id"] for m in motos}
    libres = [i for i in ACTORES_LIBRES if i not in usados]
    if libres:
        ident = libres[0]
    else:
        candidatas = [m for m in motos if m["id"] in ACTORES_LIBRES and m["id"] not in a["manuales"] and m["estado"] == "puesto"]
        if not candidatas:
            raise ErrorEscena("Ya no quedan motos para poner en un pasillo")
        quitada = random.Random(f"demo-{semilla}-{k}-actor").choice(candidatas)
        _sacar(a, quitada)
        ident = quitada["id"]
        a["avisos"].append(f"se quitó la moto del puesto {ident} para usar su actor en el pasillo")
    # Los pasillos van de Oeste a Este (desde el 2026-11-11 no hay franja Norte-Sur al Oeste de las filas).
    lugar = dict(x=round(float(cambio["x"]), 3), y=round(float(cambio["y"]), 3), yaw=0, estado="pasillo")
    _meter(a, _moto_nueva(semilla, k, catalogo, ident, lugar), catalogo)


def armar_plan(pedido, catalogo=None):
    """El armado base más los cambios, en orden: la última palabra sobre un puesto gana."""
    validar_pedido(pedido)
    catalogo = catalogo or modelos()
    a = armado_base(pedido.semilla, pedido.ocupacion, pedido.hora, pedido.clima, pedido.fecha, catalogo)
    a["manuales"] = []
    for k, cambio in enumerate(pedido.cambios):
        if cambio["tipo"] == "poner":
            _poner(a, cambio, k, pedido.semilla, catalogo)
        elif cambio["tipo"] == "quitar":
            _quitar(a, cambio)
        else:
            _pasillo(a, cambio, k, pedido.semilla, catalogo)
    a["escena"]["motos"].sort(key=lambda m: m["id"])
    return a


def cabe_referencia(puesto, polys, referencia=REFERENCIA):
    """True si la moto de referencia cabe en el puesto sin tocar ninguno de los polígonos."""
    largo, ancho = referencia
    cerca = [q for q in polys if abs(q[0][0] - puesto["cx"]) < RADIO_REFERENCIA and abs(q[0][1] - puesto["cy"]) < RADIO_REFERENCIA]
    c, s = math.cos(math.radians(puesto["yaw"])), math.sin(math.radians(puesto["yaw"]))
    rango_a = max(0.0, (L - largo) / 2 + HOLGURA_LARGO)
    rango_b = max(0.0, (W - ancho) / 2 + HOLGURA_ANCHO)
    caja = ((-largo / 2, -ancho / 2), (largo / 2, ancho / 2))
    for da in np.linspace(-rango_a, rango_a, 5):
        for db in np.linspace(-rango_b, rango_b, 7):
            poly = huella(caja, puesto["cx"] + da * c - db * s, puesto["cy"] + da * s + db * c, puesto["yaw"])
            if all(separados(poly, q) for q in cerca):
                return True
    return False


def verdad_puestos(escena, mapa, catalogo):
    """Por puesto: "ocupado" si tiene su moto, "invadido" si no la tiene pero ya no cabe otra, y si no "libre"."""
    polys = [poligono_moto(catalogo[m["modelo"]], m["x"], m["y"], m["yaw"]) for m in escena["motos"]]
    ids = {m["id"] for m in escena["motos"] if m["estado"] in EN_PUESTO}
    return np.array(["ocupado" if p["id"] in ids else "libre" if cabe_referencia(p, polys) else "invadido" for p in mapa])


def calificar(verdad, estado):
    """Compara lo que hay en un puesto con lo que dijo el modelo. Sin confirmar es duda, no falla; un puesto que no ve
    ninguna cámara no se califica."""
    if estado == "sin_camara":
        return "sin_camara"
    if estado == "sin_confirmar":
        return "duda"
    return "acierto" if (verdad == "libre") == (estado == "libre") else "falla"


def calificar_pasillo(moto, fuera):
    """Acierto si alguna moto fuera de puesto leída queda a menos de CERCA_FUERA de la moto puesta en el pasillo."""
    return "acierto" if any(math.dist((moto["x"], moto["y"]), f) <= CERCA_FUERA for f in fuera) else "falla"
