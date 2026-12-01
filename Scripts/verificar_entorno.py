"""Verifica el entorno leyendo el nivel desde el editor y comparándolo con entorno_parqueadero.py.

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\verificar_entorno.py

Comprueba: terreno; caseta (posición y caja con el techo); postes (posición, alto, Ø); cámaras (pose, altura,
focal, filmback); reflectores (posición, giro, 50 W = 5000 lm a 6000 K, conos, carcasa y brazo); los 12 Arbol_NN
(posición, alto, primeras ramas, radio de copa) y que ninguna hoja quede a menos de 50 cm de un lente o un
reflector, ni un tronco dentro del lote o la caseta. Sale con código 1 si algo falla.
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
from arboles_mallas import RUTA_DATOS  # noqa: E402
from entorno_parqueadero import (CASETA, HOLGURA_HOJAS, POSTE_DIAMETRO, REFLECTOR_CONOS,  # noqa: E402
                                 REFLECTOR_LUMENES, REFLECTOR_TEMPERATURA, TERRENO_LADO, TERRENO_Z, arboles, camaras,
                                 caseta_caja, reflector)
from layout_parqueadero import build_layout  # noqa: E402
import modelo_camara as mc  # noqa: E402
from unreal_mcp import ACTOR, OBJECT, Unreal  # noqa: E402
from verificar_parqueadero import leer_actores  # noqa: E402

TOL = 0.5  # cm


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
    cas = por_label["Caseta"]
    b = cas["bounds"]
    (x0, y0, _), (x1, y1, z1) = caseta_caja()
    pl = CASETA["placa"]
    real = (b["min"]["x"], b["min"]["y"], b["max"]["x"], b["max"]["y"], b["max"]["z"])
    esperado = (x0, min(y0, pl["y0"]), x1, max(y1, pl["y1"]), z1)
    check(all(abs(p - q) < 4 for p, q in zip(real, esperado)) and abs(b["min"]["z"]) < TOL
          and math.dist([cas["xform"]["location"][k] for k in "xyz"], (0, 0, 0)) < TOL,
          f"caseta: paredes {CASETA['x1'] - CASETA['x0']} x {CASETA['y1'] - CASETA['y0']} cm desde "
          f"({CASETA['x1'] / 100:.0f}, {CASETA['y0'] / 100:.0f}) m; con techo y placa X {real[0]:.0f} -> {real[2]:.0f}, "
          f"Y {real[1]:.0f} -> {real[3]:.0f}, alto {real[4]:.0f} (esperado {[round(v) for v in esperado]}; las ondas "
          f"de la lámina suman hasta 4 cm)")

    # Postes, cámaras y reflectores
    for p in camaras():
        b = por_label[p["poste"]]["bounds"]
        cx, cy = (b["min"]["x"] + b["max"]["x"]) / 2, (b["min"]["y"] + b["max"]["y"]) / 2
        check(math.hypot(cx - p["x"], cy - p["y"]) < TOL and abs(b["max"]["z"] - p["alto"]) < TOL
              and abs(b["max"]["x"] - b["min"]["x"] - POSTE_DIAMETRO) < TOL,
              f"{p['poste']} (poste {p['numero']}) en ({cx / 100:.2f}, {cy / 100:.2f}) m, alto {b['max']['z'] / 100:.1f} m, "
              f"Ø {b['max']['x'] - b['min']['x']:.0f} cm")
        cam = por_label[p["camara"]]
        loc, rot = cam["xform"]["location"], cam["xform"]["rotation"]
        props = json.loads(u.herramienta(OBJECT, "get_properties", instance={"refPath": cam["ref"] + ".CameraComponent"},
                                         properties=["Filmback", "CurrentFocalLength"]))
        hfov = 2 * math.degrees(math.atan(props["Filmback"]["sensorWidth"] / 2 / props["CurrentFocalLength"]))
        check(math.dist((loc["x"], loc["y"], loc["z"]), (p["cx"], p["cy"], p["cz"])) < TOL
              and abs(rot["yaw"] - p["yaw"]) < 0.05 and abs(rot["pitch"] - p["pitch"]) < 0.05
              and abs(rot["roll"] - p["roll"]) < 0.05
              and abs(hfov - mc.modelo(p["camara"][-1]).fov_h) < 0.1
              and abs(props["Filmback"]["sensorAspectRatio"] - 16 / 9) < 0.01,
              f"{p['camara']} a {loc['z'] / 100:.2f} m ({(p['alto'] - loc['z']) / 100:.1f} m bajo la punta), yaw "
              f"{rot['yaw']:.1f}, pitch {rot['pitch']:.1f}, roll {rot['roll']:.1f}, FOV h {hfov:.1f}"
              + (f" (la real {p['real']})" if p.get("real") else ""))
        luz = por_label[p["reflector"]]
        comp = next(c for c in u.herramienta(ACTOR, "get_components", actor={"refPath": luz["ref"]})
                    if "LightComponent" in c["refPath"])
        lp = json.loads(u.herramienta(OBJECT, "get_properties", instance=comp, properties=[
            "Intensity", "IntensityUnits", "Temperature", "bUseTemperature", "InnerConeAngle", "OuterConeAngle",
            "CastShadows", "Mobility"]))
        (rx, ry, rz), (rpitch, ryaw) = reflector(p)
        lloc, lrot = luz["xform"]["location"], luz["xform"]["rotation"]
        check(math.dist((lloc["x"], lloc["y"], lloc["z"]), (rx, ry, rz)) < 10
              and abs((lrot["yaw"] - ryaw + 180) % 360 - 180) < 0.05 and abs(lrot["pitch"] - rpitch) < 0.05
              and lp["IntensityUnits"] == "Lumens" and lp["Intensity"] in (0, REFLECTOR_LUMENES)
              and lp["bUseTemperature"] and abs(lp["Temperature"] - REFLECTOR_TEMPERATURA) < 1
              and (lp["InnerConeAngle"], lp["OuterConeAngle"]) == REFLECTOR_CONOS and lp["CastShadows"]
              and f"{p['reflector']}_Carcasa" in por_label and f"{p['reflector']}_Brazo" in por_label,
              f"{p['reflector']} a {lloc['z'] / 100:.2f} m ({(p['alto'] - rz) / 100:.1f} m bajo la punta, "
              f"{(rz - p['cz']) / 100:.1f} m sobre la cámara), yaw {lrot['yaw']:.0f}, pitch {lrot['pitch']:.0f}, "
              f"{REFLECTOR_LUMENES:.0f} lm ({'encendido' if lp['Intensity'] else 'apagado por la fotocelda'}), "
              f"{lp['Temperature']:.0f} K, conos {lp['InnerConeAngle']:.0f}/{lp['OuterConeAngle']:.0f}°")

    # Árboles
    datos = json.loads(RUTA_DATOS.read_text(encoding="utf-8"))
    arbs = arboles()
    reales = {a["label"]: a for a in actores if a["label"].startswith("Arbol_")}
    check(sorted(reales) == [a["nombre"] for a in arbs], f"{len(reales)} actores Arbol_NN (esperado {len(arbs)})")
    lx, ly = build_layout()["lote"]
    for a in arbs:
        act, d = reales.get(a["nombre"]), datos[a["nombre"]]
        if act is None:
            continue
        loc, b = act["xform"]["location"], act["bounds"]
        alto = b["max"]["z"] - b["min"]["z"]
        cerca = d["hojas_cercanas_cm"]
        ok = (math.dist((loc["x"], loc["y"], loc["z"]), (a["x"], a["y"], 0)) < TOL and abs(alto - a["alto"]) < 2
              and abs(d["radio_copa"] - a["radio"]) < 15 and d["hojas_desde"] >= a["ramas"] - 40
              and all(v >= HOLGURA_HOJAS for v in cerca.values())
              and not (0 <= a["x"] <= lx and 0 <= a["y"] <= ly)
              and not (CASETA["x0"] <= a["x"] <= CASETA["x1"] and CASETA["y0"] <= a["y"] <= CASETA["y1"]))
        check(ok, f"{a['nombre']} en ({loc['x'] / 100:.2f}, {loc['y'] / 100:.2f}) m: alto {alto / 100:.2f} m "
                  f"(pedido {a['alto'] / 100:.1f}), hojas desde {d['hojas_desde'] / 100:.2f} m, radio de copa "
                  f"{d['radio_copa'] / 100:.2f} m (pedido {a['radio'] / 100:.2f})"
                  + (f", podado del lado del {a['poda']['poste']}" if a.get("poda") else "")
                  + (f"; hojas más cercanas: {cerca} cm" if cerca else ""))

    print(f"\n{'TODO OK' if not errores else str(len(errores)) + ' FALLAS'}")
    sys.exit(1 if errores else 0)


if __name__ == "__main__":
    main()
