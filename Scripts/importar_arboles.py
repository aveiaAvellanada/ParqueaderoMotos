"""Importa los 12 árboles (mallas de arboles_mallas.py) a Unreal con sus texturas y materiales.

Uso (editor abierto; antes: descomprimir_arboles.py y arboles_mallas.py):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\importar_arboles.py [Arbol_NN ...]   (sin argumentos: todos)

- Texturas de cada modelo en /Game/Arboles/Texturas/<modelo>/ (una vez).
- M_ArbolHojas (hojas recortadas con el alfa de la textura, dos caras) y M_ArbolTronco (dos caras).
- Los modelos son de estilo anime (verde menta saturado, tronco gris verdoso): cada material lleva un "Tinte"
  (lineal) que lleva el color medio de la textura a un verde de follaje tropical (con variación por árbol) y a
  un tronco pardo grisáceo, sin perder las diferencias de tono de las texturas.
- /Game/Arboles/<Arbol_NN>/SM_<Arbol_NN> con una instancia de material por slot.
Los modelos tienen la licencia estándar de Sketchfab (créditos en docs/CREDITOS.md): se pueden usar y renderizar,
no redistribuir; /Content/Arboles/ no va en git.
"""
import json
import random
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from arboles_mallas import FUENTES, RUTA_DATOS, SALIDA  # noqa: E402
from generar_materiales import Grafo  # noqa: E402
from importar_motos import SM, importar_textura, licencia, nombre_asset  # noqa: E402
from unreal_mcp import ASSET, MAT_INST, OBJECT, Unreal  # noqa: E402

CARPETA = "/Game/Arboles"
HOJAS_SRGB = [(58, 88, 38), (66, 96, 42), (52, 80, 34), (72, 100, 46), (60, 86, 36), (54, 90, 44)]
TRONCO_SRGB = (92, 80, 68)
VARIACION = 0.08              # ±8 % de brillo por árbol
SEMILLA = 7


def lineal(c):
    c = np.asarray(c, float) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def color_medio(archivo, con_alfa):
    """Color medio lineal de la textura (solo los píxeles opacos si tiene alfa)."""
    im = cv2.imread(str(archivo), cv2.IMREAD_UNCHANGED)
    rgb = lineal(im[..., 2::-1][..., :3] if im.shape[2] >= 3 else im)
    if con_alfa and im.shape[2] == 4:
        return rgb[im[..., 3] > 128].mean(0)
    return rgb.reshape(-1, 3).mean(0)


def materiales_maestros(u, tex_hoja, tex_tronco):
    def grafo(nombre, defecto, hoja):
        g = Grafo(u, nombre)
        t = g.nodo("TextureSampleParameter2D", ParameterName="ColorBase", Group="Texturas",
                   Texture=defecto, SamplerType="SAMPLERTYPE_Color")
        g.salida(g.op("Multiply", t, g.vector("Tinte", [1, 1, 1]), sa="RGB"), "", "MP_BaseColor")
        g.salida(g.escalar("Rugosidad", 0.75 if hoja else 0.9), "", "MP_Roughness")
        g.salida(g.escalar("Especular", 0.35 if hoja else 0.2), "", "MP_Specular")
        if hoja:
            g.salida(t, "A", "MP_OpacityMask")
            return g.terminar(BlendMode="BLEND_Masked", OpacityMaskClipValue=0.4, TwoSided=True,
                              bUsedWithInstancedStaticMeshes=False)
        return g.terminar(TwoSided=True, bUsedWithInstancedStaticMeshes=False)

    return grafo("M_ArbolHojas", tex_hoja, True), grafo("M_ArbolTronco", tex_tronco, False)


def texturas_modelo(u, modelo, d):
    """Importa las texturas usadas por los materiales del árbol; devuelve {uri: ref}."""
    refs = {}
    for m in d["materiales"]:
        uri = m["base_tex"]
        if uri and uri not in refs:
            nombre = "T_" + nombre_asset(Path(uri).stem)
            refs[uri] = importar_textura(u, f"{CARPETA}/Texturas/{nombre_asset(modelo)}", nombre,
                                         FUENTES / modelo / uri.replace("%20", " "), "color")
    return refs


def importar(u, nombre, d, maestros, rng):
    destino = f"{CARPETA}/{nombre}"
    if u.herramienta(ASSET, "exists", path=destino):
        u.herramienta(ASSET, "delete", path=destino)
    u.herramienta(SM, "import_file", folder_path=destino, asset_name=f"SM_{nombre}",
                  source_file=str(SALIDA / nombre / "modelo.obj"), import_materials=True, import_textures=False,
                  combine_meshes=True)
    malla = {"refPath": f"{destino}/SM_{nombre}.SM_{nombre}"}
    texs = texturas_modelo(u, d["modelo"], d)
    hoja_obj = HOJAS_SRGB[rng.randrange(len(HOJAS_SRGB))]
    brillo = 1 + rng.uniform(-VARIACION, VARIACION)
    hojas = [m for m in d["materiales"] if m["hoja"] and m["base_tex"]]
    troncos = [m for m in d["materiales"] if not m["hoja"] and m["base_tex"]]
    media_hojas = np.mean([color_medio(FUENTES / d["modelo"] / m["base_tex"], True) for m in hojas], 0)
    media_tronco = np.mean([color_medio(FUENTES / d["modelo"] / m["base_tex"], False) for m in troncos], 0)
    tinte_hojas = lineal(hoja_obj) * brillo / media_hojas
    tinte_tronco = lineal(TRONCO_SRGB) * brillo / media_tronco
    slots = u.herramienta(SM, "get_material_slots", mesh=malla)
    for m in d["materiales"]:
        if m["slot"] not in slots:
            continue
        mi = u.herramienta(MAT_INST, "create", folder_path=destino, asset_name=f"MI_{nombre}_{m['indice']}",
                           parent=maestros[0] if m["hoja"] else maestros[1])
        if m["base_tex"]:
            u.herramienta(MAT_INST, "set_texture_parameter", instance=mi, name="ColorBase", value=texs[m["base_tex"]])
        r, g, b = (tinte_hojas if m["hoja"] else tinte_tronco).tolist()
        u.herramienta(MAT_INST, "set_vector_parameter", instance=mi, name="Tinte", value={"r": r, "g": g, "b": b, "a": 1})
        u.herramienta(SM, "set_material", mesh=malla, slot_name=m["slot"], material=mi)
    for a in u.herramienta(ASSET, "find_assets", folder_path=destino, name="mat_", recursive=False) or []:
        u.herramienta(ASSET, "delete", path=a)
    u.herramienta(ASSET, "save_assets", asset_paths=[])
    b = u.herramienta(SM, "get_bounds", mesh=malla)
    print(f"{nombre}: {d['triangulos']} tri, {len(slots)} slots, caja "
          f"{[round(b['max'][k] - b['min'][k]) for k in 'xyz']} cm, alto {b['max']['z']:.0f} cm, "
          f"hojas {hoja_obj} x{brillo:.2f}")
    return {k: [b["min"][k], b["max"][k]] for k in "xyz"}


def main():
    datos = json.loads(RUTA_DATOS.read_text(encoding="utf-8"))
    elegidos = sys.argv[1:] or list(datos)
    u = Unreal()
    # Texturas por defecto de los maestros: las del primer árbol.
    d0 = datos[elegidos[0]]
    t0 = texturas_modelo(u, d0["modelo"], d0)
    hoja0 = next(t0[m["base_tex"]] for m in d0["materiales"] if m["hoja"] and m["base_tex"])
    tronco0 = next(t0[m["base_tex"]] for m in d0["materiales"] if not m["hoja"] and m["base_tex"])
    maestros = materiales_maestros(u, hoja0, tronco0)
    for nombre in elegidos:
        rng = random.Random(f"{SEMILLA}-{nombre}")
        datos[nombre]["caja_unreal"] = importar(u, nombre, datos[nombre], maestros, rng)
        datos[nombre]["licencia"] = licencia_arbol(datos[nombre]["modelo"])
    RUTA_DATOS.write_text(json.dumps(datos, indent=1, ensure_ascii=False), encoding="utf-8")


def licencia_arbol(modelo):
    import importar_motos
    viejo = importar_motos.FUENTES
    importar_motos.FUENTES = FUENTES
    try:
        return licencia(modelo)
    finally:
        importar_motos.FUENTES = viejo


if __name__ == "__main__":
    main()
