"""Verifica la fase 2 leyendo el nivel desde el editor y comparándolo con entorno_parqueadero.py.

Uso: pipeline\\.venv\\Scripts\\python.exe Scripts\\verificar_entorno.py

Comprueba: 321 Arbol_### (tronco, copa, radio, altura, escala), caseta, postes, cámaras (pose, focal,
filmback), terreno, relleno instanciado y la regla de troncos (fuera del lote y la caseta, ≥ 150 cm de postes).
Sale con código 1 si algo falla.
"""
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from entorno_parqueadero import (CAMARA_HFOV, CASETA, POSTE_ALTO, POSTE_DIAMETRO, TERRENO_LADO, TERRENO_Z,  # noqa: E402
                                 arboles, camaras, problemas_troncos, relleno)
from layout_parqueadero import build_layout  # noqa: E402
from unreal_mcp import ACTOR, OBJECT, Unreal  # noqa: E402
from verificar_parqueadero import instancias_ism, leer_actores  # noqa: E402

TOL = 0.5  # cm

SCRIPT_COMPONENTES = """
import json
REFS = json.loads({refs})

def t(nombre, args):
    return execute_tool(nombre, json.dumps(args))['returnValue']

def run():
    out = []
    for r in REFS:
        fila = {{}}
        for c in ('Tronco', 'Copa'):
            fila[c] = json.loads(t('{obj}.get_properties', {{'instance': {{'refPath': r + '.' + c}},
                                   'properties': ['RelativeLocation', 'RelativeScale3D']}}))
        out.append(fila)
    return {{'comps': out}}
"""


def main():
    u = Unreal()
    errores = []

    def check(cond, msg):
        print(("  OK   " if cond else "  FALLA ") + msg)
        if not cond:
            errores.append(msg)

    refs = [r["refPath"] for r in u.actores_en_carpeta("Entorno")]
    actores = leer_actores(u, refs)
    por_label = {a["label"]: a for a in actores}
    print(f"Actores en 'Entorno': {len(actores)}")

    # Terreno y caseta
    b = por_label["Terreno"]["bounds"]
    check(abs(b["max"]["x"] - b["min"]["x"] - TERRENO_LADO) < 10 and abs(b["max"]["z"] - TERRENO_Z) < 0.01,
          f"terreno {(b['max']['x'] - b['min']['x']) / 100:.0f} m de lado a Z={b['max']['z']:.1f}")
    b = por_label["Caseta"]["bounds"]
    esperado = [CASETA["x0"], CASETA["y0"], 0, CASETA["x1"], CASETA["y1"], CASETA["alto"]]
    real = [b["min"]["x"], b["min"]["y"], b["min"]["z"], b["max"]["x"], b["max"]["y"], b["max"]["z"]]
    check(all(abs(p - q) < TOL for p, q in zip(real, esperado)),
          f"caseta X {real[0]:.0f} -> {real[3]:.0f}, Y {real[1]:.0f} -> {real[4]:.0f}, alto {real[5]:.0f}")

    # Postes y cámaras
    for p in camaras():
        b = por_label[p["poste"]]["bounds"]
        cx, cy = (b["min"]["x"] + b["max"]["x"]) / 2, (b["min"]["y"] + b["max"]["y"]) / 2
        check(math.hypot(cx - p["x"], cy - p["y"]) < TOL and abs(b["max"]["z"] - POSTE_ALTO) < TOL
              and abs(b["max"]["x"] - b["min"]["x"] - POSTE_DIAMETRO) < TOL,
              f"{p['poste']} en ({cx:.0f}, {cy:.0f}), alto {b['max']['z']:.0f}, Ø {b['max']['x'] - b['min']['x']:.0f}")
        cam = por_label[p["camara"]]
        loc, rot = cam["xform"]["location"], cam["xform"]["rotation"]
        props = json.loads(u.herramienta(OBJECT, "get_properties", instance={"refPath": cam["ref"] + ".CameraComponent"},
                                         properties=["Filmback", "CurrentFocalLength"]))
        hfov = 2 * math.degrees(math.atan(props["Filmback"]["sensorWidth"] / 2 / props["CurrentFocalLength"]))
        check(math.dist((loc["x"], loc["y"], loc["z"]), (p["cx"], p["cy"], p["cz"])) < TOL
              and abs(rot["yaw"] - p["yaw"]) < 0.05 and abs(rot["pitch"] - p["pitch"]) < 0.05
              and abs(hfov - CAMARA_HFOV) < 0.1 and abs(props["Filmback"]["sensorAspectRatio"] - 16 / 9) < 0.01,
              f"{p['camara']} en ({loc['x']:.0f}, {loc['y']:.0f}, {loc['z']:.0f}), yaw {rot['yaw']:.1f}, "
              f"pitch {rot['pitch']:.1f}, FOV h {hfov:.1f}, aspecto {props['Filmback']['sensorAspectRatio']:.3f}")

    # Árboles
    arbs = arboles()
    reales = sorted((a for a in actores if re.fullmatch(r"Arbol_\d{3}", a["label"])), key=lambda a: a["label"])
    check(len(reales) == 321, f"{len(reales)} actores Arbol_### (esperado 321)")
    check([a["label"] for a in reales] == [a["nombre"] for a in arbs], "nombres Arbol_001 ... Arbol_321 sin huecos")
    comps = []
    for i in range(0, len(reales), 60):
        codigo = SCRIPT_COMPONENTES.format(refs=repr(json.dumps([a["ref"] for a in reales[i:i + 60]])), obj=OBJECT)
        comps += u.script(codigo)["comps"]
    malos, max_err = [], 0.0
    for act, comp, a in zip(reales, comps, arbs):
        loc = act["xform"]["location"]
        copa, tronco = comp["Copa"], comp["Tronco"]
        centro = (loc["x"] + copa["RelativeLocation"]["x"], loc["y"] + copa["RelativeLocation"]["y"],
                  copa["RelativeLocation"]["z"])
        radio = 50 * copa["RelativeScale3D"]["x"]
        alto_tronco = 100 * tronco["RelativeScale3D"]["z"]
        diam_tronco = 100 * tronco["RelativeScale3D"]["x"]
        err = max(math.dist(centro, (a["cx"], a["cy"], a["zc"])), abs(radio - a["r"]), abs(alto_tronco - a["zc"]),
                  abs(diam_tronco - a["tronco_d"]), abs(loc["x"] - a["tx"]) + abs(loc["y"] - a["ty"]) + abs(loc["z"]))
        max_err = max(max_err, err)
        if err > TOL:
            malos.append(act["label"])
    check(not malos, f"tronco (posicion, alto, Ø) y copa (centro, radio) de cada arbol = datos "
                     f"(error max {max_err:.2f} cm; {len(malos)} distintos {malos[:5]})")
    variacion = [a["r"] / a["r_dato"] for a in arbs]
    diametros = [a["tronco_d"] for a in arbs]
    check(0.95 - 1e-6 <= min(variacion) and max(variacion) <= 1.05 + 1e-6,
          f"radio de copa = dato x {min(variacion):.3f} ... {max(variacion):.3f}; Ø tronco {min(diametros):.1f} ... "
          f"{max(diametros):.1f} cm")
    bajos = [a["zc"] - a["r"] for a in arbs]
    check(min(bajos) >= 300 - 1e-6, f"base de copa mas baja a {min(bajos) / 100:.2f} m (>= 3 m); "
                                    f"arbol mas alto {max(a['zc'] + a['r'] for a in arbs) / 100:.2f} m")
    subidas = [a for a in arbs if a["subida_por"]]
    check(all(a["zc"] - a["r"] >= 650 - 1e-6 for a in subidas),
          f"{len(subidas)} copas cercanas a camaras con la base a >= 6,5 m")
    for p in camaras():
        lente = (p["cx"], p["cy"], p["cz"])
        holgura = min(math.dist(lente, (a["cx"], a["cy"], a["zc"])) - a["r"] for a in arbs)
        check(holgura > 0, f"{p['camara']}: ninguna copa la envuelve (la mas cercana a {holgura:.0f} cm del lente)")
    lote = build_layout()["lote"]
    reales_troncos = [dict(nombre=a["label"], tx=a["xform"]["location"]["x"], ty=a["xform"]["location"]["y"]) for a in reales]
    check(not problemas_troncos(lote, reales_troncos), "ningun tronco en el lote, la caseta ni a < 150 cm de un poste")

    # Relleno instanciado
    fill = relleno()
    n_troncos = len(instancias_ism(u, por_label["Relleno_Troncos"]["ref"]))
    n_copas = sum(len(instancias_ism(u, por_label[f"Relleno_Copas_{k}"]["ref"])) for k in range(1, 6))
    check(n_troncos == n_copas == len(fill), f"relleno: {n_troncos} troncos y {n_copas} copas (esperado {len(fill)})")

    print(f"\n{'TODO OK' if not errores else str(len(errores)) + ' FALLAS'}")
    sys.exit(1 if errores else 0)


if __name__ == "__main__":
    main()
