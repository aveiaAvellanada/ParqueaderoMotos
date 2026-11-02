"""Franja de vegetación alrededor del lote: piso de bosque y plantas, de manera natural.

Uso (editor abierto; antes: importar_eco.py y generar_entorno.py):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\generar_vegetacion.py [--solo-plan]

Camilo: desde el borde del parqueadero hasta 3 m afuera, piso de bosque (forrest_ground_01, Poly Haven) y
arbustos, plantas y follaje (modelos de eco/), "de manera orgánica que parezca natural".
- Piso: M_Terreno (en el actor Terreno) mezcla la tierra de antes con el piso de bosque según la distancia al
  rectángulo del lote (esquinas redondeadas): bosque hasta ~3 m, con el borde irregular (ruido de ±45 cm y 60 cm
  de transición). Se moja con la lluvia (parámetro Humedad, como el concreto).
- Plantas: muestreo de Poisson (cada planta respeta el radio de su copa) con una densidad hecha de manchas
  (grupos de una misma especie), las bajas (helechos, monsteras) hacia el lote y las altas (palmas, bananos,
  arbolitos) hacia afuera. Giro y escala (0,8-1,2) al azar; semilla fija.
- Se dejan libres: la caseta y su placa, los postes (nada a menos de 1,2 m; hasta 2,6 m solo plantas de menos
  de 1 m), los troncos de los árboles, la calzada de la entrada y todo lo que taparía, desde alguna cámara, un punto
  de un puesto que esa cámara ve (rayos a 5 puntos por puesto a 55 cm, como cobertura_camaras.py).
- Una instancia (ISM) por tipo de planta en la carpeta "Vegetacion" del Outliner. Es idempotente.
"""
import json
import math
import random
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cobertura_camaras import puntos_moto, tapados_por_troncos  # noqa: E402
from eco_mallas import RUTA_DATOS  # noqa: E402
from entorno_parqueadero import (CASETA, POSTES, RUTA_CAMARAS_AJUSTADAS, arboles, camaras, caseta_caja,  # noqa: E402
                                 en_entrada)
from generar_materiales import Grafo  # noqa: E402
from layout_parqueadero import build_layout  # noqa: E402
from unreal_mcp import (ACTOR, ASSET, MAT_INST, OBJECT, SCENE, Unreal, crear_ism, hex_a_lineal,  # noqa: E402
                        matriz)

CARPETA = "Vegetacion"
ANCHO_FRANJA = 300            # cm desde el borde del lote
BORDE_LOTE = 25               # las plantas empiezan a 25 cm del borde (no tapan las líneas)
SEMILLA = 2026
COBERTURA = 0.95              # suma de las áreas de copa / área de la franja (las copas se solapan un poco)
MANCHAS = 26                  # grupos de una misma especie
POSTE_LIBRE, POSTE_BAJO, ALTO_BAJO = 120, 260, 100
TRONCO_LIBRE = 40             # cm más allá del radio del tronco
# Tipo de planta: (peso, distancia mínima al lote en cm). Las altas van hacia afuera.
TIPOS = {"helecho": (3.0, 0), "monstera": (2.2, 30), "arbusto": (2.6, 60), "juncos": (0.6, 120),
         "banano": (1.0, 160), "palma": (0.9, 180), "arbolito": (0.5, 200)}
TEX = {"color": "/Game/Eco/Piso/T_PisoBosque_color.T_PisoBosque_color",
       "normal": "/Game/Eco/Piso/T_PisoBosque_normal.T_PisoBosque_normal",
       "rugosidad": "/Game/Eco/Piso/T_PisoBosque_rugosidad.T_PisoBosque_rugosidad"}
TAMANO_BOSQUE = 250           # cm que cubre una repetición de la textura del piso
COLOR_TIERRA = "#8A7B66"      # el de antes (generar_entorno.py, MI_Tierra)


# --- piso ---------------------------------------------------------------------------------------
def material_terreno(u):
    lx, ly = build_layout()["lote"]
    g = Grafo(u, "M_Terreno")
    wp = g.nodo("WorldPosition")
    xy = g.nodo("ComponentMask", R=True, G=True, B=False, A=False)
    g.unir(wp, "", xy, "None")
    # Distancia (cm) al rectángulo del lote: |max(|p - c| - h, 0)|.
    centro = g.nodo("Constant2Vector", R=lx / 2, G=ly / 2)
    v = g.nodo("Abs")
    g.unir(g.op("Subtract", xy, centro), "", v, "None")
    afuera = g.op("Max", g.op("Subtract", v, centro), g.nodo("Constant", R=0.0))
    d = g.nodo("SquareRoot")
    g.unir(g.op("DotProduct", afuera, afuera), "", d, "None")
    ruido = g.nodo("Noise", Scale=0.006, Levels=2, OutputMin=-1.0, OutputMax=1.0)
    dn = g.op("Add", d, g.op("Multiply", ruido, g.escalar("RuidoBorde", 45.0, "Bosque")))
    t = g.op("Divide", g.op("Subtract", dn, g.escalar("AnchoBosque", ANCHO_FRANJA - 20, "Bosque")),
             g.escalar("Transicion", 60.0, "Bosque"))
    sat = g.nodo("Saturate")
    g.unir(t, "", sat, "None")
    bosque = g.nodo("OneMinus")
    g.unir(sat, "", bosque, "None")

    uv = g.op("Divide", xy, g.escalar("TamanoBosque", TAMANO_BOSQUE, "Bosque"))

    def tex(nombre, ruta, sampler):
        e = g.nodo("TextureSampleParameter2D", ParameterName=nombre, Group="Bosque", Texture={"refPath": ruta},
                   SamplerType=sampler)
        g.unir(uv, "", e, "UVs")
        return e

    c_b = tex("ColorBosque", TEX["color"], "SAMPLERTYPE_Color")
    n_b = tex("NormalBosque", TEX["normal"], "SAMPLERTYPE_Normal")
    r_b = tex("RugosidadBosque", TEX["rugosidad"], "SAMPLERTYPE_LinearColor")
    tierra = g.vector("ColorTierra", [hex_a_lineal(COLOR_TIERRA)[k] for k in "rgb"], "Tierra")

    def mezcla(a, b, sa="", sb=""):
        e = g.nodo("LinearInterpolate")
        g.unir(a, sa, e, "A")
        g.unir(b, sb, e, "B")
        g.unir(bosque, "", e, "Alpha")
        return e

    color = mezcla(tierra, g.op("Multiply", c_b, g.vector("TinteBosque", [1, 1, 1], "Bosque"), sa="RGB"))
    rug = mezcla(g.nodo("Constant", R=1.0), r_b, sb="R")
    # Normal OpenGL (Poly Haven) -> DirectX: se invierte el verde.
    n_dx = g.op("Multiply", n_b, g.nodo("Constant3Vector", Constant={"r": 1, "g": -1, "b": 1, "a": 1}), sa="RGB")
    normal = mezcla(g.nodo("Constant3Vector", Constant={"r": 0, "g": 0, "b": 1, "a": 1}), n_dx)
    color_h, rug_h = g.humedad(color, rug)
    g.salida(color_h, "", "MP_BaseColor")
    g.salida(rug_h, "", "MP_Roughness")
    g.salida(normal, "", "MP_Normal")
    maestro = g.terminar(bUsedWithInstancedStaticMeshes=False)
    ruta = "/Game/Materiales/MI_Terreno"
    if not u.herramienta(ASSET, "exists", path=ruta):
        u.herramienta(MAT_INST, "create", folder_path="/Game/Materiales", asset_name="MI_Terreno", parent=maestro)
    u.herramienta(ASSET, "save_assets", asset_paths=[ruta])
    return {"refPath": f"{ruta}.MI_Terreno"}


# --- plantas ------------------------------------------------------------------------------------
def distancia_lote(x, y, lx, ly):
    dx = max(abs(x - lx / 2) - lx / 2, 0.0)
    dy = max(abs(y - ly / 2) - ly / 2, 0.0)
    return math.hypot(dx, dy)


def plan_vegetacion(semilla=SEMILLA):
    """Lista de plantas [{planta, x, y, yaw, escala, alto, radio}] y el número de candidatas rechazadas."""
    rng = random.Random(semilla)
    datos = json.loads(RUTA_DATOS.read_text(encoding="utf-8"))
    por_tipo = {}
    for nombre, d in datos.items():
        por_tipo.setdefault(d["tipo"], []).append(nombre)
    lx, ly = build_layout()["lote"]
    (cx0, cy0, _), (cx1, cy1, _) = caseta_caja()
    pl = CASETA["placa"]
    caseta = (min(cx0, pl["x0"]) - 40, min(cy0, pl["y0"]) - 40, max(cx1, pl["x1"]) + 40, max(cy1, pl["y1"]) + 40)
    troncos = [(a["x"], a["y"]) for a in arboles()]

    # Rayos de oclusión: lente -> puntos de los puestos que ve cada cámara.
    ajustes = json.loads(RUTA_CAMARAS_AJUSTADAS.read_text(encoding="utf-8"))
    puestos = {s["id"]: s for s in build_layout()["puestos"]}
    rayos = []
    for p in camaras():
        lente = np.array([p["cx"], p["cy"], p["cz"]])
        pts = np.array([pt for i in ajustes[p["camara"]]["puestos"] for pt in puntos_moto(puestos[i])], float)
        rayos.append((lente, pts))

    def tapa(x, y, r, h):
        cil = np.array([[x, y, r, h]])
        return any(tapados_por_troncos(lente, pts, cil).any() for lente, pts in rayos)

    # Manchas: centro, radio de influencia y tipo dominante.
    perimetro = []
    for _ in range(4000):
        x, y = rng.uniform(-ANCHO_FRANJA, lx + ANCHO_FRANJA), rng.uniform(-ANCHO_FRANJA, ly + ANCHO_FRANJA)
        if BORDE_LOTE < distancia_lote(x, y, lx, ly) < ANCHO_FRANJA:
            perimetro.append((x, y))
    tipos, pesos = zip(*((t, v[0]) for t, v in TIPOS.items()))
    manchas = [(*perimetro[rng.randrange(len(perimetro))], rng.uniform(250, 700), rng.choices(tipos, pesos)[0])
               for _ in range(MANCHAS)]

    def densidad(x, y):
        return 0.25 + sum(math.exp(-((x - mx) ** 2 + (y - my) ** 2) / (2 * mr ** 2)) for mx, my, mr, _ in manchas)

    def tipo_en(x, y, d):
        candidatos = []
        for mx, my, mr, t in manchas:
            w = math.exp(-((x - mx) ** 2 + (y - my) ** 2) / (2 * mr ** 2))
            if d >= TIPOS[t][1]:
                candidatos.append((w, t))
        if candidatos and rng.random() < max(w for w, _ in candidatos) * 1.5:
            return max(candidatos)[1]
        validos = [t for t in tipos if d >= TIPOS[t][1]]
        return rng.choices(validos, [TIPOS[t][0] for t in validos])[0]

    area = 2 * (lx + ly) * (ANCHO_FRANJA - BORDE_LOTE) + math.pi * ANCHO_FRANJA ** 2
    objetivo = COBERTURA * area
    plantas, cubierto, rechazos = [], 0.0, {"caseta": 0, "poste": 0, "tronco": 0, "camara": 0, "espacio": 0}
    intentos = 0
    while cubierto < objetivo and intentos < 60000:
        intentos += 1
        x, y = rng.uniform(-ANCHO_FRANJA, lx + ANCHO_FRANJA), rng.uniform(-ANCHO_FRANJA, ly + ANCHO_FRANJA)
        d = distancia_lote(x, y, lx, ly)
        if not BORDE_LOTE < d < ANCHO_FRANJA or rng.random() > densidad(x, y) / 1.6:
            continue
        tipo = tipo_en(x, y, d)
        nombre = rng.choice(por_tipo[tipo])
        escala = rng.uniform(0.8, 1.2)
        alto, radio = datos[nombre]["alto"] * escala, datos[nombre]["radio"] * escala
        # Que la copa no se meta en el lote más de 40 cm.
        if d - radio < -40 + BORDE_LOTE:
            radio_max = d + 40 - BORDE_LOTE
            if radio_max < 40:
                continue
            escala *= radio_max / radio
            alto, radio = alto * radio_max / radio, radio_max
        if caseta[0] - radio < x < caseta[2] + radio and caseta[1] - radio < y < caseta[3] + radio:
            rechazos["caseta"] += 1
            continue
        dp = min(math.hypot(x - p["x"], y - p["y"]) for p in POSTES)
        if dp < POSTE_LIBRE + radio * 0.5 or (dp < POSTE_BAJO and alto > ALTO_BAJO):
            rechazos["poste"] += 1
            continue
        if any(math.hypot(x - tx, y - ty) < TRONCO_LIBRE + 40 + radio * 0.4 for tx, ty in troncos):
            rechazos["tronco"] += 1
            continue
        if any(math.hypot(x - q["x"], y - q["y"]) < 0.75 * (radio + q["radio"]) for q in plantas):
            rechazos["espacio"] += 1
            continue
        if tapa(x, y, radio * 0.6, alto * 0.85):
            rechazos["camara"] += 1
            continue
        plantas.append(dict(planta=nombre, tipo=tipo, x=round(x, 1), y=round(y, 1), yaw=round(rng.uniform(0, 360), 1),
                            escala=round(escala, 3), alto=round(alto, 1), radio=round(radio, 1)))
        cubierto += math.pi * radio ** 2
    # La calzada de la entrada queda libre. Se filtra al final para no cambiar las plantas del resto de la franja.
    antes = len(plantas)
    plantas = [q for q in plantas if not en_entrada(q["x"], q["y"], q["radio"] * 0.6)]
    rechazos["entrada"] = antes - len(plantas)
    return plantas, rechazos


def main():
    plantas, rechazos = plan_vegetacion()
    conteo = {}
    for q in plantas:
        conteo[q["planta"]] = conteo.get(q["planta"], 0) + 1
    print(f"{len(plantas)} plantas; rechazadas por {rechazos}; por modelo {dict(sorted(conteo.items()))}")
    (Path(__file__).resolve().parent / "datos" / "vegetacion.json").write_text(
        json.dumps(plantas, indent=1, ensure_ascii=False), encoding="utf-8")
    if "--solo-plan" in sys.argv:
        return
    u = Unreal()
    terreno = material_terreno(u)
    piso = next(r for r in u.actores_en_carpeta("Entorno/Terreno") if u.herramienta(ACTOR, "get_label", actor=r) == "Terreno")
    u.herramienta(OBJECT, "set_properties", instance={"refPath": piso["refPath"] + ".StaticMeshComponent0"},
                  values=json.dumps({"OverrideMaterials": [terreno]}))
    print(f"Borradas {u.borrar_carpeta(CARPETA)} instancias anteriores")
    for nombre in sorted(conteo):
        inst = [matriz(q["x"], q["y"], 0, q["escala"], q["escala"], q["escala"], yaw=q["yaw"])
                for q in plantas if q["planta"] == nombre]
        crear_ism(u, f"Veg_{nombre}", CARPETA, f"/Game/Eco/{nombre}/SM_{nombre}.SM_{nombre}", None, inst)
    u.guardar_y_recargar()
    print("Nivel guardado y recargado")


if __name__ == "__main__":
    main()
