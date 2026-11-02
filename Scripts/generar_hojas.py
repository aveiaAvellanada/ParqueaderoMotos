"""Hojas secas en 3D sobre el piso del lote, repartidas en capas que cada escena combina a su manera.

Uso (editor abierto; antes: generar_parqueadero.py y generar_entrada.py):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\generar_hojas.py [--hoja salida.png]

Reemplazan a las calcomanías de hojas: eran planas (la sombra iba pintada), demasiado anaranjadas e iguales en todas las
escenas. Ahora cada hoja es una malla pequeña, curvada y doblada por el nervio, así que recibe luz y proyecta su sombra
según el sol de la escena, y se oscurece y brilla con la lluvia (M_HojaSeca, parámetro Humedad, lo maneja clima.py).
- Color: atlas procedural de hojas con nervaduras y manchas, con los cafés apagados de la foto
  docs/referencias/flechas_pasillo.webp.
- Reparto: pocas y sueltas en todo el lote, con manchas de mayor densidad (ruido a gran escala), más cerca de los
  árboles, algunas en grupos pequeños y arrastradas por el viento contra los topes.
- Capas: CAPAS mallas estáticas (todas las hojas de una capa en una sola malla, ya en coordenadas del nivel), actores
  Hojas_N en la carpeta "Hojas" del Outliner. capas_hojas(semilla) sortea cuáles se ven y poblar_hojas() las aplica.
Es idempotente.
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from entorno_parqueadero import ENTRADA, arboles  # noqa: E402
from generar_materiales import Grafo, instancia  # noqa: E402
from gltf_a_obj import escribir_obj  # noqa: E402
from importar_motos import SM, importar_textura  # noqa: E402
from layout_parqueadero import build_layout  # noqa: E402
from unreal_mcp import ACTOR, ASSET, NIVEL, OBJECT, SCENE, SIN_COLISION, Unreal, transform  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
TRABAJO = RAIZ / "Recursos" / "hojas"
CARPETA = "Hojas"
CARPETA_ASSETS = "/Game/Hojas"
SEMILLA = 41
CAPAS = 6
MEZCLA_CAPAS = {1: 0.15, 2: 0.35, 3: 0.35, 4: 0.15}    # cuántas capas se ven en una escena
DENSIDAD_BASE = 0.2           # hojas por m² de una capa, sin contar las manchas ni los árboles
DENSIDAD_ARBOL = 0.9          # hojas por m² de más bajo una copa
ALCANCE_ENTRADA = 800         # cm del ramal, desde el lote, con hojas
PROB_GRUPO = 0.15             # hojas que caen con 2 a 5 vecinas
PROB_TOPE = 0.2               # topes con hojas arrastradas contra ellos
LARGO = (5.5, 15.0)           # cm
SECCIONES = 7                 # cortes a lo largo de una hoja
LADO_CELDA = 512
CELDAS = 4                    # atlas de 4 x 4 hojas
# Colores de las hojas de la foto (sRGB), apagados; algunas oscuras y alguna aún amarillenta.
PALETA = [(139, 98, 72), (164, 120, 88), (120, 84, 62), (178, 140, 100), (96, 70, 54), (150, 105, 70), (152, 138, 84),
          (112, 92, 70)]


# --- textura ------------------------------------------------------------------------------------
def celda_hoja(rng):
    """Una hoja en un cuadro (BGR): el eje largo es horizontal, con nervio central y nervaduras laterales."""
    n = LADO_CELDA
    rgb = np.array(PALETA[rng.integers(len(PALETA))], float) * rng.uniform(0.88, 1.08)
    img = np.ones((n, n, 3), np.float32) * rgb[::-1]

    def ruido(sigma):
        c = cv2.GaussianBlur(rng.normal(0, 1, (n, n)).astype(np.float32), (0, 0), sigma)
        return c / (c.std() + 1e-6)

    img *= (1 + 0.14 * ruido(38) + 0.07 * ruido(9))[..., None]
    manchas = np.clip(ruido(16) - 1.1, 0, 1)                  # zonas podridas
    img *= (1 - 0.5 * manchas)[..., None]
    borde = np.abs(np.arange(n) / (n - 1) - 0.5) * 2
    img *= (1 - 0.3 * np.clip(borde - 0.6, 0, 1) / 0.4)[:, None, None]       # orillas más oscuras y secas
    trazo = np.zeros((n, n), np.uint8)
    cv2.line(trazo, (0, n // 2), (n - 1, n // 2), 255, 7, cv2.LINE_AA)
    for x in range(30, n, 58):
        for signo in (-1, 1):
            cv2.line(trazo, (x, n // 2), (x + 70, n // 2 + signo * n // 2), 150, 3, cv2.LINE_AA)
    img *= (1 - 0.3 * cv2.GaussianBlur(trazo, (0, 0), 1.2).astype(np.float32)[..., None] / 255)
    return np.clip(img, 0, 255).astype(np.uint8)


def atlas(rng):
    return np.vstack([np.hstack([celda_hoja(rng) for _ in range(CELDAS)]) for _ in range(CELDAS)])


# --- reparto ------------------------------------------------------------------------------------
def plan_capa(capa):
    """[(x, y, largo)] de una capa, en cm. Determinista."""
    rng = random.Random(f"{SEMILLA}-{capa}")
    np_rng = np.random.default_rng(SEMILLA * 100 + capa)
    d = build_layout()
    lx, ly = d["lote"]
    # Manchas de densidad a gran escala: entre casi nada y el triple.
    campo = cv2.GaussianBlur(np_rng.normal(0, 1, (120, 90)).astype(np.float32), (0, 0), 6)
    campo = np.clip(1.0 + 1.3 * campo / campo.std(), 0.12, 3.0)
    copas = [(a["x"], a["y"], a["radio"] * 1.5) for a in arboles()]
    x0, x1, y0, y1 = -ALCANCE_ENTRADA, lx + 60, -60.0, ly + 60

    def densidad(x, y):
        i = min(int((y - y0) / (y1 - y0) * campo.shape[0]), campo.shape[0] - 1)
        j = min(int((x - x0) / (x1 - x0) * campo.shape[1]), campo.shape[1] - 1)
        cerca = sum(math.exp(-((x - ax) ** 2 + (y - ay) ** 2) / (2 * r * r)) for ax, ay, r in copas)
        return DENSIDAD_BASE * float(campo[i, j]) + DENSIDAD_ARBOL * cerca

    def largo():
        return min(LARGO[1], max(LARGO[0], rng.lognormvariate(math.log(8.5), 0.3)))

    area = (x1 - x0) * (y1 - y0) / 1e4
    tope = 4.0
    out = []
    for _ in range(round(area * tope)):
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        if x < 0 and not ENTRADA["y0"] < y < ENTRADA["y1"]:
            continue
        if rng.random() * tope > densidad(x, y):
            continue
        out.append((x, y, largo()))
        if rng.random() < PROB_GRUPO:
            for _ in range(rng.randint(2, 5)):
                out.append((x + rng.gauss(0, 16), y + rng.gauss(0, 16), largo()))
    for t in d["topes"]:
        if rng.random() < PROB_TOPE:
            # El viento las deja contra un costado largo del tope.
            lado = rng.choice((t[1] - 6, t[3] + 6))
            for _ in range(rng.randint(3, 8)):
                out.append((rng.uniform(t[0] - 8, t[2] + 8), lado + rng.gauss(0, 6), largo()))
    return out


# --- malla --------------------------------------------------------------------------------------
def malla_capa(hojas, rng):
    """Une las hojas en una sola malla: posiciones, normales, UV e índices. Marco del nivel con Y invertida (OBJ)."""
    s = np.linspace(0, 1, SECCIONES)
    t = np.array([-1.0, 0.0, 1.0])
    ss, tt = np.meshgrid(s, t, indexing="ij")
    ss, tt = ss.ravel(), tt.ravel()
    malla = []
    for j in range(SECCIONES - 1):
        for i in range(2):
            a, b = j * 3 + i, j * 3 + i + 1
            c, d = (j + 1) * 3 + i, (j + 1) * 3 + i + 1
            malla += [(a, b, c), (b, d, c)]     # antihorario visto desde arriba en el OBJ (t crece hacia -Y)
    malla = np.array(malla, np.int64)
    n = len(hojas)
    pos, nrm, uv, idx = [], [], [], []
    for k, (x, y, largo) in enumerate(hojas):
        ancho = largo * rng.uniform(0.3, 0.55)
        media = np.sin(np.pi * ss) ** 0.75 * ancho / 2
        curva, pliegue, torsion = rng.uniform(-0.1, 0.32), rng.uniform(0.0, 0.5), rng.uniform(-0.35, 0.35)
        px = (ss - 0.5) * largo
        py = tt * media
        pz = curva * largo * (2 * ss - 1) ** 2 + pliegue * np.abs(tt) * media + torsion * tt * media * (2 * ss - 1)
        pz = pz - pz.min() + 0.45                       # apoyada, por encima de las líneas pintadas
        a, inclina = rng.uniform(0, 2 * math.pi), rng.uniform(-0.1, 0.1)
        pz = pz + inclina * px
        ca, sa = math.cos(a), math.sin(a)
        p = np.c_[x + px * ca - py * sa, -(y + px * sa + py * ca), np.maximum(pz, 0.35)]
        # Normales de la superficie, por diferencias sobre la rejilla.
        g = p.reshape(SECCIONES, 3, 3)
        ds = np.gradient(g, axis=0)
        dt = np.gradient(g, axis=1)
        m = np.cross(ds, dt).reshape(-1, 3)
        m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
        m[m[:, 2] < 0] *= -1
        ci, cj = rng.randrange(CELDAS), rng.randrange(CELDAS)
        margen = 0.04
        u = (ci + margen + (1 - 2 * margen) * ss) / CELDAS
        v = (cj + 0.5 + (0.5 - margen) * tt * np.sin(np.pi * ss) ** 0.75) / CELDAS
        pos.append(p)
        nrm.append(m)
        uv.append(np.c_[u, v])
        idx.append(malla + k * len(ss))
    return np.vstack(pos), np.vstack(nrm), np.vstack(uv), np.vstack(idx), n


def material(u, textura):
    g = Grafo(u, "M_HojaSeca")
    col = g.nodo("TextureSampleParameter2D", ParameterName="Color", Group="Texturas", Texture=textura,
                 SamplerType="SAMPLERTYPE_Color")
    base = g.op("Multiply", col, g.vector("Tinte", [1, 1, 1]), sa="RGB")
    color, rugosidad = g.humedad(base, g.escalar("Rugosidad", 0.68))
    g.salida(color, "", "MP_BaseColor")
    g.salida(rugosidad, "", "MP_Roughness")
    return g.terminar(TwoSided=True)


# --- por escena ---------------------------------------------------------------------------------
def capas_hojas(semilla):
    """Capas que se ven en la escena: unas escenas tienen pocas hojas y otras muchas. Determinista."""
    rng = random.Random(f"hojas-{semilla}")
    n = rng.choices(list(MEZCLA_CAPAS), list(MEZCLA_CAPAS.values()))[0]
    return sorted(rng.sample(range(1, CAPAS + 1), n))


def refs_hojas(u):
    refs = [r["refPath"] for r in u.actores_en_carpeta(CARPETA)]
    etiquetas = u.lote([(f"{ACTOR}.get_label", {"actor": {"refPath": r}}) for r in refs])
    return {int(e.split("_")[1]): r for e, r in zip(etiquetas, refs) if e.startswith("Hojas_")}


def poblar_hojas(u, capas, refs=None):
    refs = refs or refs_hojas(u)
    u.lote([(f"{OBJECT}.set_properties", {"instance": {"refPath": r + ".StaticMeshComponent0"},
                                          "values": json.dumps({"bVisible": k in capas})}) for k, r in sorted(refs.items())])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hoja", help="PNG con el atlas de hojas, para revisarlo")
    args = ap.parse_args()
    TRABAJO.mkdir(parents=True, exist_ok=True)
    np_rng = np.random.default_rng(SEMILLA)
    img = atlas(np_rng)
    archivo = TRABAJO / "T_HojasSecas.png"
    cv2.imwrite(str(archivo), img)
    if args.hoja:
        cv2.imwrite(args.hoja, cv2.resize(img, (1024, 1024), interpolation=cv2.INTER_AREA))
    u = Unreal()
    print(f"Borrados {u.borrar_carpeta(CARPETA)} actores anteriores")
    if u.herramienta(ASSET, "exists", path=CARPETA_ASSETS):
        u.herramienta(ASSET, "delete", path=CARPETA_ASSETS)
    tex = importar_textura(u, CARPETA_ASSETS, "T_HojasSecas", archivo, "color")
    mi = instancia(u, "MI_HojaSeca", material(u, tex))
    props = {"Mobility": "Movable", "bVisible": False, "CastShadow": True, "BodyInstance": SIN_COLISION,
             "bReceivesDecals": False}
    for capa in range(1, CAPAS + 1):
        hojas = plan_capa(capa)
        pos, nrm, uv, idx, n = malla_capa(hojas, random.Random(f"malla-{SEMILLA}-{capa}"))
        obj = TRABAJO / f"capa_{capa}.obj"
        escribir_obj({"0": [(pos, nrm, uv, idx)]}, obj, "generar_hojas.py")
        nombre = f"SM_Hojas_{capa}"
        u.herramienta(SM, "import_file", folder_path=CARPETA_ASSETS, asset_name=nombre, source_file=str(obj),
                      import_materials=True, import_textures=False, combine_meshes=True)
        malla = {"refPath": f"{CARPETA_ASSETS}/{nombre}.{nombre}"}
        for slot in u.herramienta(SM, "get_material_slots", mesh=malla):
            u.herramienta(SM, "set_material", mesh=malla, slot_name=slot, material=mi)
        for a in u.herramienta(ASSET, "find_assets", folder_path=CARPETA_ASSETS, name="mat_", recursive=False) or []:
            u.herramienta(ASSET, "delete", path=a)
        a = u.herramienta(SCENE, "add_to_scene_from_asset", asset_path=malla["refPath"], name=f"Hojas_{capa}",
                          xform=transform(0, 0, 0))
        u.herramienta(SCENE, "set_actor_folder", actor=a, folder_path=CARPETA)
        u.herramienta(ACTOR, "add_tag", actor=a, tag="hojas")
        u.herramienta(OBJECT, "set_properties", instance={"refPath": a["refPath"] + ".StaticMeshComponent0"},
                      values=json.dumps(props))
        print(f"Capa {capa}: {n} hojas, {len(idx)} triángulos", flush=True)
    u.herramienta(ASSET, "save_assets", asset_paths=[NIVEL])
    u.herramienta(ASSET, "save_assets", asset_paths=[])


if __name__ == "__main__":
    main()
