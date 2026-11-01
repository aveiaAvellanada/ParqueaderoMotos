"""Desgaste del piso del lote con calcomanías (decals): manchas de aceite, hojas caídas y huellas de llantas.

Uso (editor abierto; antes: generar_parqueadero.py, generar_motos.py y generar_entorno.py):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\generar_calcomanias.py [--solo-plan]

- Aceite: en el 40 % de los puestos, una mancha donde queda el motor (cerca del centro del puesto), de 25 a 65 cm,
  oscura y algo brillante; en los pasillos, unas pocas gotas sueltas.
- Hojas: bajo las copas de los 12 árboles, sobre el lote y la franja, más densas cerca del tronco.
- Huellas: franjas de suciedad de llantas a lo largo del centro de los pasillos y de la franja oeste (por donde
  circulan las motos), con huecos y opacidad variable.
Texturas procedurales (Recursos/calcomanias/, semilla fija) y un material M_Calcomania (decal diferido): color =
textura x Tinte x color del decal, opacidad = alfa x Opacidad x alfa del color del decal (cada calcomanía varía su
opacidad sin crear instancias nuevas). Las motos no reciben calcomanías (generar_motos.py: bReceivesDecals).
Actores DecalActor en la carpeta "Calcomanias" del Outliner. Es idempotente.
"""
import json
import math
import random
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from entorno_parqueadero import arboles  # noqa: E402
from generar_materiales import Grafo  # noqa: E402
from importar_motos import importar_textura  # noqa: E402
from layout_parqueadero import build_layout  # noqa: E402
from unreal_mcp import ACTOR, ASSET, MAT_INST, NIVEL, OBJECT, SCENE, Unreal, transform  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
TRABAJO = RAIZ / "Recursos" / "calcomanias"
CARPETA = "Calcomanias"
CARPETA_ASSETS = "/Game/Calcomanias"
SEMILLA = 31
PROFUNDIDAD = 15              # cm: la caja del decal llega 15 cm sobre y bajo el piso
PROB_ACEITE = 0.40
VARIANTES = {"Aceite": 4, "Hojas": 3, "Huellas": 2}
MATERIALES = {   # tinte lineal, rugosidad
    "Aceite": ((0.012, 0.011, 0.010), 0.22),
    "Hojas": ((1.0, 1.0, 1.0), 0.7),
    "Huellas": ((0.035, 0.032, 0.028), 0.65),
}


# --- texturas -----------------------------------------------------------------------------------
def ruido(lado, rng, sigma):
    return cv2.GaussianBlur(rng.normal(0, 1, (lado, lado)).astype(np.float32), (0, 0), sigma)


def textura_aceite(rng, lado=512):
    """Mancha irregular: centro más denso, borde difuso con lóbulos y salpicaduras alrededor."""
    yy, xx = np.mgrid[:lado, :lado] / lado - 0.5
    ang = np.arctan2(yy, xx)
    # Borde ondulado suave (solo armónicos bajos y poca amplitud: con más, la mancha parecía una estrella).
    lobulos = sum(rng.uniform(0.01, 0.035) * np.cos(k * ang + rng.uniform(0, 6.3)) for k in (2, 3, 4))
    lobulos = lobulos + 0.02 * cv2.resize(ruido(32, rng, 2), (lado, lado)) / 1.0
    r = np.hypot(xx, yy) / (0.33 + lobulos)
    # Borde definido (el aceite empapa el concreto hasta un límite claro) y el centro más saturado.
    a = np.clip((1.0 - r) * 4, 0, 1) * (0.7 + 0.3 * np.clip(1.2 - r, 0, 1))
    a *= np.clip(0.85 + 0.25 * ruido(lado, rng, 6) / (ruido(lado, rng, 6).std() + 1e-6) * 0.3, 0.5, 1)
    a += np.clip(ruido(lado, rng, 2.5) * 2.2 - 2.4, 0, 1) * (np.hypot(xx, yy) < 0.48)        # gotitas
    a *= np.clip((0.5 - np.hypot(xx, yy)) * 12, 0, 1)
    rgb = np.full((lado, lado, 3), 255, np.uint8)
    return np.dstack([rgb, np.clip(a * 255, 0, 255).astype(np.uint8)])


def textura_hojas(rng, lado=1024, n=260):
    """Hojas sueltas (secas, amarillas y verdes) sobre fondo transparente, más densas al centro."""
    img = np.zeros((lado, lado, 4), np.uint8)
    colores = [(70, 95, 120), (40, 80, 140), (35, 110, 150), (30, 60, 90), (40, 95, 60), (30, 75, 50), (25, 60, 110)]
    for _ in range(n):
        r = abs(rng.normal(0, 0.22)) * lado
        t = rng.uniform(0, 2 * np.pi)
        cx, cy = lado / 2 + r * np.cos(t), lado / 2 + r * np.sin(t)
        if not (25 < cx < lado - 25 and 25 < cy < lado - 25):
            continue
        largo, ancho = rng.uniform(14, 30), rng.uniform(6, 13)
        c = np.array(colores[rng.integers(len(colores))], float) * rng.uniform(0.75, 1.2)
        cv2.ellipse(img, (int(cx), int(cy)), (int(largo), int(ancho)), rng.uniform(0, 180), 0, 360,
                    (*np.clip(c, 0, 255).astype(int).tolist(), 255), -1, cv2.LINE_AA)
        cv2.line(img, (int(cx - largo * 0.8), int(cy)), (int(cx + largo * 0.8), int(cy)), (*(c * 0.6).astype(int).tolist(), 255), 1)
    return img


def textura_huellas(rng, ancho=256, largo=1024):
    """Franja de suciedad de llantas: rayas paralelas a lo largo, más marcadas en dos carriles."""
    x = np.arange(ancho) / ancho
    carriles = np.exp(-((x - 0.3) / 0.12) ** 2) + np.exp(-((x - 0.7) / 0.12) ** 2)
    rayas = cv2.GaussianBlur(rng.normal(0, 1, (1, ancho)).astype(np.float32), (0, 0), 2)[0]
    a = (0.5 * carriles + 0.25 * np.clip(rayas, 0, None))[None, :] * np.ones((largo, 1))
    variacion = cv2.resize(ruido(64, rng, 3), (ancho, largo))
    a *= np.clip(0.6 + 0.6 * variacion, 0, 1.3)
    a *= np.clip(np.minimum(np.arange(largo), largo - 1 - np.arange(largo)) / (0.15 * largo), 0, 1)[:, None]
    a *= np.clip(np.minimum(x, 1 - x) / 0.12, 0, 1)[None, :]
    rgb = np.full((largo, ancho, 3), 255, np.uint8)
    return np.dstack([rgb, np.clip(a * 255, 0, 255).astype(np.uint8)])


def texturas():
    TRABAJO.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEMILLA)
    rutas = {}
    for tipo, n in VARIANTES.items():
        for k in range(1, n + 1):
            img = {"Aceite": textura_aceite, "Hojas": textura_hojas, "Huellas": textura_huellas}[tipo](rng)
            rutas[f"{tipo}_{k}"] = TRABAJO / f"T_{tipo}_{k}.png"
            cv2.imwrite(str(rutas[f"{tipo}_{k}"]), img)
    return rutas


# --- plan ---------------------------------------------------------------------------------------
def pasillos():
    """Bandas libres (y0, y1) entre las filas de puestos y el ancho de la franja oeste (x1)."""
    filas = sorted({(p["rect"][1], p["rect"][3]) for p in build_layout()["puestos"]})
    huecos = [(a[1], b[0]) for a, b in zip(filas, filas[1:]) if b[0] - a[1] > 100]
    x_oeste = min(p["rect"][0] for p in build_layout()["puestos"] if p["modulo"] != "Sencillo_N" and p["modulo"] != "Sencillo_S")
    return huecos, x_oeste


def plan_calcomanias(semilla=SEMILLA):
    """[{tipo, variante, x, y, yaw, ancho, largo, opacidad}] en cm."""
    rng = random.Random(semilla)
    d = build_layout()
    lx, ly = d["lote"]
    out = []
    for p in d["puestos"]:
        if rng.random() < PROB_ACEITE:
            c, s = math.cos(math.radians(p["yaw"])), math.sin(math.radians(p["yaw"]))
            a, b = rng.uniform(-25, 15), rng.uniform(-8, 8)
            tam = rng.uniform(25, 65)
            out.append(dict(tipo="Aceite", variante=rng.randint(1, VARIANTES["Aceite"]), x=p["cx"] + a * c - b * s,
                            y=p["cy"] + a * s + b * c, yaw=rng.uniform(0, 360), ancho=tam, largo=tam * rng.uniform(0.8, 1.4),
                            opacidad=rng.uniform(0.55, 0.95)))
    huecos, x_oeste = pasillos()
    for y0, y1 in huecos:
        yc = (y0 + y1) / 2
        x = x_oeste
        while x < lx - 150:
            largo = rng.uniform(300, 650)
            if rng.random() < 0.8:
                out.append(dict(tipo="Huellas", variante=rng.randint(1, VARIANTES["Huellas"]), x=x + largo / 2,
                                y=yc + rng.uniform(-25, 25), yaw=rng.uniform(-3, 3), ancho=rng.uniform(90, 140), largo=largo,
                                opacidad=rng.uniform(0.35, 0.6)))
            for _ in range(rng.randint(0, 2)):          # gotas sueltas de aceite en el pasillo
                tam = rng.uniform(12, 30)
                out.append(dict(tipo="Aceite", variante=rng.randint(1, VARIANTES["Aceite"]), x=x + rng.uniform(0, largo),
                                y=yc + rng.uniform(-60, 60), yaw=rng.uniform(0, 360), ancho=tam, largo=tam,
                                opacidad=rng.uniform(0.3, 0.6)))
            x += largo + rng.uniform(40, 250)
    y = min(y0 for y0, _ in huecos)
    while y < max(y1 for _, y1 in huecos):               # franja oeste (Norte-Sur)
        largo = rng.uniform(300, 650)
        if rng.random() < 0.8:
            out.append(dict(tipo="Huellas", variante=rng.randint(1, VARIANTES["Huellas"]), x=x_oeste / 2 + rng.uniform(-20, 20),
                            y=y + largo / 2, yaw=90 + rng.uniform(-3, 3), ancho=rng.uniform(80, 120), largo=largo,
                            opacidad=rng.uniform(0.3, 0.5)))
        y += largo + rng.uniform(40, 250)
    for a in arboles():
        n = round(a["radio"] / 100 * 3)
        for _ in range(n):
            r = abs(rng.gauss(0, a["radio"] * 0.55))
            t = rng.uniform(0, 2 * math.pi)
            x, y = a["x"] + r * math.cos(t), a["y"] + r * math.sin(t)
            if -300 < x < lx + 300 and -300 < y < ly + 300:
                tam = rng.uniform(90, 170)
                out.append(dict(tipo="Hojas", variante=rng.randint(1, VARIANTES["Hojas"]), x=x, y=y, yaw=rng.uniform(0, 360),
                                ancho=tam, largo=tam, opacidad=rng.uniform(0.6, 1.0)))
    return [{k: (round(v, 1) if isinstance(v, float) else v) for k, v in c.items()} for c in out]


# --- Unreal -------------------------------------------------------------------------------------
def material_maestro(u, defecto):
    g = Grafo(u, "M_Calcomania")
    t = g.nodo("TextureSampleParameter2D", ParameterName="Textura", Group="Calcomania", Texture=defecto,
               SamplerType="SAMPLERTYPE_Color")
    dc = g.nodo("DecalColor")
    color = g.op("Multiply", g.op("Multiply", t, g.vector("Tinte", [1, 1, 1], "Calcomania"), sa="RGB"), dc, sb="RGB")
    alfa = g.op("Multiply", g.op("Multiply", t, g.escalar("Opacidad", 1.0, "Calcomania"), sa="A"), dc, sb="A")
    g.salida(color, "", "MP_BaseColor")
    g.salida(g.escalar("Rugosidad", 0.6, "Calcomania"), "", "MP_Roughness")
    g.salida(alfa, "", "MP_Opacity")
    return g.terminar(MaterialDomain="MD_DeferredDecal", BlendMode="BLEND_Translucent",
                      bUsedWithInstancedStaticMeshes=False)


def main():
    plan = plan_calcomanias()
    cuenta = {}
    for c in plan:
        cuenta[c["tipo"]] = cuenta.get(c["tipo"], 0) + 1
    print(f"{len(plan)} calcomanías: {cuenta}")
    (RAIZ / "Scripts" / "datos" / "calcomanias.json").write_text(json.dumps(plan, indent=1), encoding="utf-8")
    if "--solo-plan" in sys.argv:
        return
    u = Unreal()
    # Se rehace todo (las texturas no se pueden reimportar encima): primero los actores que usan los materiales.
    print(f"Borradas {u.borrar_carpeta(CARPETA)} calcomanías anteriores")
    if u.herramienta(ASSET, "exists", path=CARPETA_ASSETS):
        u.herramienta(ASSET, "delete", path=CARPETA_ASSETS)
    rutas = texturas()
    texs = {k: importar_textura(u, f"{CARPETA_ASSETS}/Texturas", f"T_{k}", p, "color") for k, p in rutas.items()}
    maestro = material_maestro(u, texs["Aceite_1"])
    mis = {}
    for k, tex in texs.items():
        tipo = k.split("_")[0]
        nombre = f"MI_{k}"
        ruta = f"{CARPETA_ASSETS}/{nombre}"
        if not u.herramienta(ASSET, "exists", path=ruta):
            u.herramienta(MAT_INST, "create", folder_path=CARPETA_ASSETS, asset_name=nombre, parent=maestro)
        mi = {"refPath": f"{ruta}.{nombre}"}
        (r, g, b), rug = MATERIALES[tipo]
        u.herramienta(MAT_INST, "set_texture_parameter", instance=mi, name="Textura", value=tex)
        u.herramienta(MAT_INST, "set_vector_parameter", instance=mi, name="Tinte", value={"r": r, "g": g, "b": b, "a": 1})
        u.herramienta(MAT_INST, "set_scalar_parameter", instance=mi, name="Rugosidad", value=rug)
        mis[k] = mi
    u.herramienta(ASSET, "save_assets", asset_paths=[])
    creados = u.lote([(f"{SCENE}.add_to_scene_from_class", {
        "actor_type": {"refPath": "/Script/Engine.DecalActor"}, "name": f"{c['tipo']}_{i:03d}",
        "xform": transform(c["x"], c["y"], 0, yaw=c["yaw"], pitch=-90)}) for i, c in enumerate(plan)])
    llamadas = []
    for a, c in zip(creados, plan):
        llamadas.append((f"{SCENE}.set_actor_folder", {"actor": a, "folder_path": f"{CARPETA}/{c['tipo']}"}))
        llamadas.append((f"{OBJECT}.set_properties", {"instance": {"refPath": a["refPath"] + ".NewDecalComponent"}, "values": json.dumps({
            "DecalMaterial": mis[f"{c['tipo']}_{c['variante']}"], "DecalSize": {"x": PROFUNDIDAD, "y": c["largo"] / 2, "z": c["ancho"] / 2},
            "DecalColor": {"r": 1, "g": 1, "b": 1, "a": c["opacidad"]}, "FadeScreenSize": 0.0})}))
        # Íconos del editor (sprite y flecha de cada decal): en el visor de trabajo parecían papelitos en el piso.
        for comp in ("Sprite", "ArrowComponent0"):
            llamadas.append((f"{OBJECT}.set_properties", {"instance": {"refPath": a["refPath"] + "." + comp},
                                                          "values": json.dumps({"bVisible": False})}))
    u.lote(llamadas)
    # Las motos no reciben calcomanías (por si el pool se creó antes de este cambio).
    motos = u.actores_en_carpeta("Motos")
    u.lote([(f"{OBJECT}.set_properties", {"instance": {"refPath": r["refPath"] + ".StaticMeshComponent0"},
                                           "values": json.dumps({"bReceivesDecals": False})}) for r in motos])
    u.herramienta(ASSET, "save_assets", asset_paths=[NIVEL])
    print(f"{len(creados)} calcomanías creadas; {len(motos)} motos sin calcomanías")


if __name__ == "__main__":
    main()
