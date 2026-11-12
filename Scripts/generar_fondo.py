"""Fondo de las cámaras: pasto en vez de tierra y árboles lejanos alrededor del lote.

Uso (editor abierto; antes: importar_arboles.py, importar_eco.py, generar_vegetacion.py y sombras_este.py):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\generar_fondo.py [--solo-plan]

- El terreno de afuera (más allá de la franja de 3 m) pasa de tierra a pasto verde opaco (parámetro ColorTierra de
  MI_Terreno), como el césped del campus que se ve en la foto de la caseta.
- Árboles: las 12 mallas de los árboles de Camilo (con escala 0,8-1,3 y giro al azar) entre DIST_MIN y DIST_MAX
  del lote, en bosquecillos con huecos, más algunas plantas grandes (palmas, bananos) en el borde de cada grupo.
  A más de 8 m del lote no pueden tapar ningún puesto desde las cámaras (están todas a menos de 3 m del borde y
  miran hacia adentro): solo llenan el fondo.
- Sombras del Este (desde 2026-11-11): los árboles de fondo al Este del lote no dan sombra, porque estaban al azar y
  sombreaban la mañana en otros sitios que el video real. En su lugar van invisibles, solo para la sombra, los árboles
  de Scripts/datos/sombras_este.json (sombras_este.py, ajustados al video de las 07:00).
Una ISM por malla (y por si da sombra) en la carpeta "Fondo" del Outliner. Semilla fija; idempotente.
"""
import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from entorno_parqueadero import CASETA, arboles, en_entrada  # noqa: E402
from generar_vegetacion import distancia_lote  # noqa: E402
from layout_parqueadero import build_layout  # noqa: E402
from unreal_mcp import MAT_INST, ASSET, Unreal, crear_ism, hex_a_lineal, matriz  # noqa: E402

CARPETA = "Fondo"
SEMILLA = 77
DIST_MIN, DIST_MAX = 1200, 4500      # cm desde el borde del lote
GRUPOS = 34                          # bosquecillos
ARBOLES_POR_GRUPO = (3, 9)
PLANTAS_GRANDES = ["Palma_1", "Palma_2", "Banano_1", "Banano_2", "Arbolito"]
COLOR_PASTO = "#58623A"              # césped tropical algo seco, visto de lejos
SOMBRAS_ESTE = Path(__file__).resolve().parent / "datos" / "sombras_este.json"
# Invisible y con sombra: solo cuenta para la luz del sol.
SOLO_SOMBRA = {"bVisible": False, "bCastHiddenShadow": True, "bAffectDistanceFieldLighting": False,
               "bVisibleInRayTracing": False, "bVisibleInReflectionCaptures": False}
# Copias de cada árbol de sombra (giro y escala): una copa sola deja pasar mucha luz entre las hojas y la sombra salía
# moteada, mientras que la del video es casi sólida (acierto sol/sombra del piso 0,76 con una copia).
COPIAS_SOMBRA = ((0.0, 1.0), (120.0, 0.93), (240.0, 0.86))


def plan_fondo(semilla=SEMILLA):
    rng = random.Random(semilla)
    lx, ly = build_layout()["lote"]
    mallas = [a["nombre"] for a in arboles()]
    out = []

    def libre(x, y, r):
        return all(math.hypot(x - q["x"], y - q["y"]) > 0.8 * (r + q["r"]) for q in out)

    for _ in range(GRUPOS):
        # Centro del grupo a una distancia al azar, en cualquier lado del lote (la caseta queda despejada).
        while True:
            x = rng.uniform(-DIST_MAX, lx + DIST_MAX)
            y = rng.uniform(-DIST_MAX, ly + DIST_MAX)
            d = distancia_lote(x, y, lx, ly)
            if DIST_MIN + 300 < d < DIST_MAX - 300:
                break
        n = rng.randint(*ARBOLES_POR_GRUPO)
        for _ in range(n * 4):
            if n == 0:
                break
            px, py = x + rng.gauss(0, 550), y + rng.gauss(0, 550)
            if not DIST_MIN < distancia_lote(px, py, lx, ly) < DIST_MAX:
                continue
            escala = rng.uniform(0.8, 1.3)
            malla = rng.choice(mallas)
            r = 350 * escala
            if libre(px, py, r):
                out.append(dict(malla=f"/Game/Arboles/{malla}/SM_{malla}", x=round(px), y=round(py), r=r,
                                yaw=round(rng.uniform(0, 360)), escala=round(escala, 3)))
                n -= 1
        for _ in range(rng.randint(1, 4)):        # plantas grandes en el borde del grupo
            t = rng.uniform(0, 2 * math.pi)
            px, py = x + 900 * math.cos(t) + rng.gauss(0, 200), y + 900 * math.sin(t) + rng.gauss(0, 200)
            if DIST_MIN - 400 < distancia_lote(px, py, lx, ly) < DIST_MAX and libre(px, py, 150):
                p = rng.choice(PLANTAS_GRANDES)
                out.append(dict(malla=f"/Game/Eco/{p}/SM_{p}", x=round(px), y=round(py), r=150,
                                yaw=round(rng.uniform(0, 360)), escala=round(rng.uniform(0.9, 1.4), 3)))
    return [p for p in out if not en_entrada(p["x"], p["y"], p["r"] * 0.6)]   # la calzada de la entrada queda libre


def main():
    plan = plan_fondo()
    print(f"{len(plan)} árboles y plantas de fondo en {len({p['malla'] for p in plan})} mallas")
    (Path(__file__).resolve().parent / "datos" / "fondo.json").write_text(json.dumps(plan, indent=1), encoding="utf-8")
    if "--solo-plan" in sys.argv:
        return
    u = Unreal()
    c = hex_a_lineal(COLOR_PASTO)
    u.herramienta(MAT_INST, "set_vector_parameter", instance={"refPath": "/Game/Materiales/MI_Terreno.MI_Terreno"},
                  name="ColorTierra", value=c)
    u.herramienta(ASSET, "save_assets", asset_paths=["/Game/Materiales/MI_Terreno"])
    print(f"Borradas {u.borrar_carpeta(CARPETA)} instancias anteriores")
    lx = build_layout()["lote"][0]
    for malla in sorted({p["malla"] for p in plan}):
        nombre = malla.rsplit("/", 1)[1]
        for sombra in (True, False):
            inst = [matriz(p["x"], p["y"], 0, p["escala"], p["escala"], p["escala"], yaw=p["yaw"]) for p in plan
                    if p["malla"] == malla and (p["x"] <= lx) == sombra]
            if inst:
                crear_ism(u, f"Fondo_{nombre[3:]}" + ("" if sombra else "_SinSombra"), CARPETA, f"{malla}.{nombre}",
                          None, inst, sombra=sombra)
    este = json.loads(SOMBRAS_ESTE.read_text(encoding="utf-8"))["arboles"] if SOMBRAS_ESTE.exists() else []
    for malla in sorted({p["malla"] for p in este}):
        nombre = malla.rsplit("/", 1)[1]
        inst = [matriz(p["x"], p["y"], 0, p["escala"] * f, p["escala"] * f, p["escala"] * f, yaw=(p["yaw"] + g) % 360)
                for p in este if p["malla"] == malla for g, f in COPIAS_SOMBRA]
        crear_ism(u, f"SombraEste_{nombre[3:]}", CARPETA, f"{malla}.{nombre}", None, inst, propiedades=SOLO_SOMBRA)
    print(f"{len(este)} árboles invisibles con la sombra del Este" if este else f"Falta {SOMBRAS_ESTE.name}: sin sombras del Este")
    u.guardar_y_recargar()
    print("Nivel guardado y recargado")


if __name__ == "__main__":
    main()
