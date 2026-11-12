"""Verifica la fase 1 leyendo el nivel desde el editor y comparándolo con el layout (apéndice A).

Uso: pipeline\\.venv\\Scripts\\python.exe Scripts\\verificar_parqueadero.py [--plano docs/capturas/plano.png]

Comprueba: 364 Puesto_### (nombres, carpetas, tags, posición, yaw), 257 líneas (86 amarillas, 28 blanco hueso),
208 topes,
bounds del piso = lote, puestos dentro del lote y sin solaparse, líneas y topes sin cruzar puestos.
Sale con código 1 si algo falla.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generar_parqueadero import LINEAS  # noqa: E402
from layout_parqueadero import build_layout  # noqa: E402
from unreal_mcp import ACTOR, OBJECT, SCENE, Unreal  # noqa: E402

TOL = 0.05  # cm
LINEAS_ESPERADAS = {"blanca": 143, "amarilla": 86, "crema": 28}
COLOR_PLANO = {"blanca": (230, 236, 242), "amarilla": (176, 211, 227), "crema": (205, 219, 230)}   # BGR, como el video

SCRIPT_LECTURA = """
import json
REFS = json.loads({refs})

def t(nombre, args):
    return execute_tool(nombre, json.dumps(args))['returnValue']

def run():
    out = []
    for r in REFS:
        a = {{'refPath': r}}
        out.append({{'ref': r,
                     'label': t('{actor}.get_label', {{'actor': a}}),
                     'xform': t('{actor}.get_actor_transform', {{'actor': a}}),
                     'bounds': t('{actor}.get_actor_bounds', {{'actor': a}}),
                     'tags': t('{actor}.get_tags', {{'actor': a}})}})
    return {{'actores': out}}
"""


def rect_de_bounds(b):
    return [b["min"]["x"], b["min"]["y"], b["max"]["x"], b["max"]["y"]]


def rect_de_matriz(m, mitad=50.0):
    """Rectángulo XY de una instancia de cubo de 100 cm sin giro, a partir de su matriz."""
    t = m["transform"]
    sx, sy = abs(t["xPlane"]["x"]) * mitad, abs(t["yPlane"]["y"]) * mitad
    x, y = t["wPlane"]["x"], t["wPlane"]["y"]
    return [x - sx, y - sy, x + sx, y + sy]


def solapan(a, b, eps=TOL):
    return min(a[2], b[2]) - max(a[0], b[0]) > eps and min(a[3], b[3]) - max(a[1], b[1]) > eps


def cerca(a, b):
    return all(abs(p - q) <= TOL for p, q in zip(a, b))


def leer_actores(u, refs, tam=60):
    out = []
    for i in range(0, len(refs), tam):
        codigo = SCRIPT_LECTURA.format(refs=repr(json.dumps(refs[i:i + tam])), actor=ACTOR)
        out += u.script(codigo)["actores"]
    return out


def instancias_ism(u, actor_ref):
    comps = u.herramienta(ACTOR, "get_components", actor={"refPath": actor_ref},
                          component_type={"refPath": "/Script/Engine.InstancedStaticMeshComponent"})
    datos = json.loads(u.herramienta(OBJECT, "get_properties", instance=comps[0], properties=["PerInstanceSMData"]))
    return datos["PerInstanceSMData"]


def dibujar_plano(d, ruta, px_por_cm=0.25, margen=40):
    """Plano 2D del layout (Norte arriba, +X a la derecha) para comparar con la captura cenital."""
    import cv2
    import numpy as np
    lx, ly = d["lote"]
    w, h = int(lx * px_por_cm) + 2 * margen, int(ly * px_por_cm) + 2 * margen
    img = np.full((h, w, 3), 255, np.uint8)

    def p(x, y):
        return int(round(margen + x * px_por_cm)), int(round(margen + y * px_por_cm))

    def caja(r, color, grosor=-1):
        cv2.rectangle(img, p(r[0], r[1]), p(r[2], r[3]), color, grosor)

    caja([0, 0, lx, ly], (138, 142, 142))                       # piso (BGR de #8E8E8A)
    for r, pintura in zip(d["lineas"], d["lineas_pintura"]):
        caja(r, COLOR_PLANO[pintura])
    for r in d["topes"]:
        caja(r, (184, 189, 189))                                 # #BDBDB8
    for s in d["puestos"]:
        caja(s["rect"], (217, 127, 61), 1)                       # contorno del marcador
    for m in d["modulos"]:
        cv2.putText(img, m["nombre"], p(lx + 5, m["y0"] + m["largo"] / 2), cv2.FONT_HERSHEY_SIMPLEX, 0.3, (0, 0, 0), 1)
    cv2.putText(img, "N", (w // 2 - 6, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 200), 2)
    cv2.imwrite(str(ruta), img)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plano", help="ruta PNG donde dibujar el plano 2D de referencia")
    args = ap.parse_args()

    d = build_layout()
    lote_x, lote_y = d["lote"]
    u = Unreal()
    errores = []

    def check(cond, msg):
        print(("  OK   " if cond else "  FALLA ") + msg)
        if not cond:
            errores.append(msg)

    refs = [r["refPath"] for r in u.actores_en_carpeta("Parqueadero")]
    actores = leer_actores(u, refs)
    por_label = {a["label"]: a for a in actores}
    print(f"Actores en 'Parqueadero': {len(actores)}")

    # Carpetas
    carpetas = set(u.herramienta(SCENE, "get_folders"))
    esperadas = {"Parqueadero/Piso", "Parqueadero/Lineas", "Parqueadero/Topes"} | {
        f"Parqueadero/Puestos/{s['modulo']}" for s in d["puestos"]}
    check(esperadas <= carpetas, f"carpetas del Outliner ({len(esperadas)} esperadas)")

    # Piso
    piso = por_label.get("Piso_Lote")
    check(piso is not None, "existe Piso_Lote")
    if piso:
        b = piso["bounds"]
        dims = (b["max"]["x"] - b["min"]["x"], b["max"]["y"] - b["min"]["y"])
        check(cerca(rect_de_bounds(b), [0, 0, lote_x, lote_y]) and abs(b["max"]["z"]) <= TOL,
              f"bounds del piso {dims[0]:.1f} x {dims[1]:.1f}, cara superior Z={b['max']['z']:.2f} "
              f"(esperado {lote_x} x {lote_y}, Z=0)")

    # Líneas y topes (ISM)
    por_pintura = {p: [rect_de_matriz(m) for m in instancias_ism(u, por_label[e]["ref"])] if e in por_label else []
                   for e, p in LINEAS.items()}
    for pintura, esperado in LINEAS_ESPERADAS.items():
        n = len(por_pintura[pintura])
        check(n == d["lineas_pintura"].count(pintura) == esperado, f"{n} lineas {pintura}s (esperado {esperado})")
    iters = {p: iter(v) for p, v in por_pintura.items()}     # cada ISM en el orden del layout
    lineas = [next(iters[p], None) for p in d["lineas_pintura"]]
    topes = [rect_de_matriz(m) for m in instancias_ism(u, por_label["Topes"]["ref"])]
    total = sum(len(v) for v in por_pintura.values())
    check(total == len(d["lineas"]) == 257, f"{total} lineas (esperado 257)")
    check(len(topes) == len(d["topes"]) == 208, f"{len(topes)} topes (esperado 208)")
    check(all(a is not None and cerca(a, b) for a, b in zip(lineas, d["lineas"])), "lineas en las posiciones del layout")
    check(all(cerca(a, b) for a, b in zip(topes, d["topes"])), "topes en las posiciones del layout")

    # Puestos
    puestos = sorted((a for a in actores if re.fullmatch(r"Puesto_\d{3}", a["label"])), key=lambda a: a["label"])
    check(len(puestos) == 364, f"{len(puestos)} actores Puesto_### (esperado 364)")
    check([a["label"] for a in puestos] == [f"Puesto_{i:03d}" for i in range(1, 365)],
          "nombres Puesto_001 ... Puesto_364 sin huecos ni repetidos")
    rects = [rect_de_bounds(a["bounds"]) for a in puestos]
    malos = []
    for a, s, r in zip(puestos, d["puestos"], rects):
        loc, rot = a["xform"]["location"], a["xform"]["rotation"]
        tags = set(a["tags"])
        ok = (cerca(r, s["rect"]) and abs(loc["x"] - s["cx"]) <= TOL and abs(loc["y"] - s["cy"]) <= TOL
              and abs(((rot["yaw"] - s["yaw"]) + 180) % 360 - 180) <= 0.01
              and {"puesto", f"modulo:{s['modulo']}", f"indice:{s['i']}"} <= tags)
        if not ok:
            malos.append(a["label"])
    check(not malos, f"posición, yaw y tags de cada puesto = layout ({len(malos)} distintos: {malos[:5]})")
    fuera = [a["label"] for a, r in zip(puestos, rects)
             if r[0] < -TOL or r[1] < -TOL or r[2] > lote_x + TOL or r[3] > lote_y + TOL]
    check(not fuera, f"ningun puesto sale del lote ({len(fuera)} fuera)")
    pares = [(puestos[i]["label"], puestos[j]["label"]) for i in range(len(rects)) for j in range(i + 1, len(rects))
             if solapan(rects[i], rects[j])]
    check(not pares, f"ningun par de puestos se solapa ({len(pares)} pares)")
    cruces = sum(1 for r in rects for q in lineas + topes if solapan(r, q))
    check(cruces == 0, f"ninguna linea ni tope cruza un puesto ({cruces} cruces)")
    por_modulo = {}
    for s in d["puestos"]:
        por_modulo[s["modulo"].rsplit("_", 1)[0] if s["modulo"].startswith("Doble") else s["modulo"]] = \
            por_modulo.get(s["modulo"].rsplit("_", 1)[0] if s["modulo"].startswith("Doble") else s["modulo"], 0) + 1
    print("  Puestos por modulo:", por_modulo)

    if args.plano:
        dibujar_plano(d, args.plano)
        print("Plano de referencia:", args.plano)

    print(f"\n{'TODO OK' if not errores else str(len(errores)) + ' FALLAS'}")
    sys.exit(1 if errores else 0)


if __name__ == "__main__":
    main()
