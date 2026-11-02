"""Importa los modelos de moto (glTF de Sketchfab) a Unreal con materiales PBR, Nanite y créditos.

Uso (editor abierto; antes: descomprimir_motos.py):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\importar_motos.py [carpeta ...]   (sin argumentos: todas)

Por cada carpeta de Recursos/motos que esté en motos.MODELOS:
1. Convierte scene.gltf a OBJ normalizado al largo real del modelo (gltf_a_obj.py): centrado, apoyado en Z = 0,
   largo en X. StaticMeshTools.import_file solo acepta FBX/OBJ.
2. Lo importa como /Game/Motos/<Carpeta>/SM_<Carpeta> (un slot por material de glTF) y activa Nanite.
3. Importa sus texturas y crea una instancia de M_MotoPBR por material (color base, metal/rugosidad, normal
   OpenGL -> DirectX, emisivo). Los vidrios (BLEND/transmisión) quedan opacos, oscuros y brillantes: Nanite
   no admite translucidez y así las 340 motos se pueden dibujar.
4. Guarda la caja medida, los materiales y la licencia en Scripts/datos/modelos_moto.json.
"""
import json
import re
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generar_materiales import Grafo  # noqa: E402
from gltf_a_obj import convertir  # noqa: E402
from motos import MODELOS, RUTA_INFO_MODELOS  # noqa: E402
from unreal_mcp import ASSET, MAT_INST, OBJECT, Unreal  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
FUENTES = RAIZ / "Recursos" / "motos"
OBJS = RAIZ / "Recursos" / "motos_obj"
SM = "editor_toolset.toolsets.static_mesh.StaticMeshTools"
TEX = "editor_toolset.toolsets.texture.TextureTools"
MAESTRO = "M_MotoPBR"
BASICAS = {"T_Blanco": ("color", 255), "T_BlancoLineal": ("lineal", 255), "T_NormalPlana": ("normal", None)}
VIDRIO = dict(color=[0.02, 0.025, 0.03], metalico=0.0, rugosidad=0.05)
SATURACION_PINTURA = (0.22, 0.42)    # desde qué saturación un color cuenta como pintura
LUZ_MINIMA_PINTURA = (0.012, 0.03)   # y desde qué luminancia (lineal)


def nombre_asset(carpeta):
    return re.sub(r"[^A-Za-z0-9]", "_", carpeta).strip("_")


def asegurar_basicas(u):
    """Texturas de relleno (blanco sRGB, blanco lineal y normal plana) para los parámetros sin textura."""
    destino = RAIZ / "Recursos" / "texturas" / "basicas"
    destino.mkdir(parents=True, exist_ok=True)
    for nombre, (tipo, valor) in BASICAS.items():
        archivo = destino / f"{nombre}.png"
        img = np.full((4, 4, 3), valor, np.uint8) if valor is not None else np.dstack(
            [np.full((4, 4), 255, np.uint8), np.full((4, 4), 128, np.uint8), np.full((4, 4), 128, np.uint8)])
        cv2.imwrite(str(archivo), img)   # BGR: la normal plana queda RGB (128, 128, 255)
        importar_textura(u, "/Game/Motos/Comun", nombre, archivo, tipo)


def importar_textura(u, carpeta, nombre, archivo, tipo):
    ruta = f"{carpeta}/{nombre}"
    if not u.herramienta(ASSET, "exists", path=ruta):
        u.herramienta(TEX, "import_file", folder_path=carpeta, asset_name=nombre, source_file=str(archivo))
    props = {"color": {"CompressionSettings": "TC_Default", "SRGB": True},
             "lineal": {"CompressionSettings": "TC_Default", "SRGB": False},
             "normal": {"CompressionSettings": "TC_Normalmap", "SRGB": False}}[tipo]
    props["MipGenSettings"] = "TMGS_FromTextureGroup"
    ref = {"refPath": f"{ruta}.{nombre}"}
    u.herramienta(OBJECT, "set_properties", instance=ref, values=json.dumps(props))
    return ref


def pintar(g, color):
    """Color de la moto en cada escena: reemplaza el tono solo donde el modelo tiene pintura (color saturado), así las
    llantas, el cromo y los asientos negros no cambian, y conserva sus luces y sombras (luminancia / LuzPintura).

    El color llega en los Custom Primitive Data del componente (0-2: color, 3: activo), uno por actor y sin crear
    instancias. Sin datos (las personas, que usan este mismo material) vale 0 y el material no cambia nada."""
    canales = []
    for k, c in enumerate("RGB"):
        m = g.nodo("ComponentMask", R=k == 0, G=k == 1, B=k == 2, A=False)
        g.unir(color, "", m, "None")
        canales.append(m)
    alto = g.op("Max", g.op("Max", canales[0], canales[1]), canales[2])
    bajo = g.op("Min", g.op("Min", canales[0], canales[1]), canales[2])
    saturacion = g.op("Divide", g.op("Subtract", alto, bajo), g.op("Max", alto, g.nodo("Constant", R=0.02)))
    mascara = g.nodo("SmoothStep")
    g.unir(g.nodo("Constant", R=SATURACION_PINTURA[0]), "", mascara, "Min")
    g.unir(g.nodo("Constant", R=SATURACION_PINTURA[1]), "", mascara, "Max")
    g.unir(saturacion, "", mascara, "Value")
    gris = g.nodo("Desaturation")
    g.unir(color, "", gris, "None")
    # Casi negro no es pintura: ahí la saturación es solo ruido (llantas, plásticos oscuros).
    luz_r = g.nodo("ComponentMask", R=True, G=False, B=False, A=False)
    g.unir(gris, "", luz_r, "None")
    claro = g.nodo("SmoothStep")
    g.unir(g.nodo("Constant", R=LUZ_MINIMA_PINTURA[0]), "", claro, "Min")
    g.unir(g.nodo("Constant", R=LUZ_MINIMA_PINTURA[1]), "", claro, "Max")
    g.unir(luz_r, "", claro, "Value")
    mascara = g.op("Multiply", mascara, claro)
    relieve = g.op("Min", g.op("Divide", gris, g.escalar("LuzPintura", 0.1)), g.nodo("Constant", R=1.6))
    nuevo = g.nodo("VectorParameter", ParameterName="ColorEscena", DefaultValue={"r": 0, "g": 0, "b": 0, "a": 0},
                   Group="Escena", bUseCustomPrimitiveData=True, PrimitiveDataIndex=0)
    activo = g.nodo("ScalarParameter", ParameterName="ColorActivo", DefaultValue=0.0, Group="Escena",
                    bUseCustomPrimitiveData=True, PrimitiveDataIndex=3)
    mezcla = g.nodo("LinearInterpolate")
    g.unir(color, "", mezcla, "A")
    g.unir(g.op("Multiply", nuevo, relieve), "", mezcla, "B")
    g.unir(g.op("Multiply", mascara, activo), "", mezcla, "Alpha")
    return mezcla


def material_maestro(u):
    """M_MotoPBR: el modelo de material de glTF (metal/rugosidad) con texturas y factores como parámetros."""
    g = Grafo(u, MAESTRO)
    blanco = "/Game/Motos/Comun/T_Blanco.T_Blanco"

    def tex(nombre, defecto, sampler):
        return g.nodo("TextureSampleParameter2D", ParameterName=nombre, Group="Texturas",
                      Texture={"refPath": defecto}, SamplerType=sampler)

    base = tex("ColorBase", blanco, "SAMPLERTYPE_Color")
    mr = tex("MetalRugosidad", "/Game/Motos/Comun/T_BlancoLineal.T_BlancoLineal", "SAMPLERTYPE_LinearColor")
    nor = tex("Normal", "/Game/Motos/Comun/T_NormalPlana.T_NormalPlana", "SAMPLERTYPE_Normal")
    emi = tex("Emisivo", blanco, "SAMPLERTYPE_Color")
    color = pintar(g, g.op("Multiply", base, g.vector("FactorColor", [1, 1, 1]), sa="RGB"))
    metal = g.op("Multiply", mr, g.escalar("FactorMetalico", 0.0), sa="B")
    rug = g.op("Multiply", mr, g.escalar("FactorRugosidad", 0.6), sa="G")
    # glTF usa normales OpenGL (verde hacia arriba); Unreal, DirectX: se invierte el verde.
    nor_dx = g.op("Multiply", nor, g.nodo("Constant3Vector", Constant={"r": 1, "g": -1, "b": 1, "a": 1}), sa="RGB")
    emisivo = g.op("Multiply", emi, g.vector("FactorEmisivo", [0, 0, 0]), sa="RGB")
    g.salida(color, "", "MP_BaseColor")
    g.salida(metal, "", "MP_Metallic")
    g.salida(rug, "", "MP_Roughness")
    g.salida(nor_dx, "", "MP_Normal")
    g.salida(emisivo, "", "MP_EmissiveColor")
    return g.terminar(bUsedWithInstancedStaticMeshes=False, bUsedWithNanite=True)


def licencia(carpeta):
    texto = (FUENTES / carpeta / "license.txt").read_text(encoding="utf-8", errors="replace")

    def campo(k):
        m = re.search(rf"\*\s*{k}:\s*(.+)", texto)
        return m.group(1).strip() if m else ""

    return {"titulo": campo("title"), "fuente": campo("source"), "autor": campo("author"),
            "licencia": campo("license type")}


def importar(u, carpeta, maestro):
    cfg = MODELOS[carpeta]
    nombre = nombre_asset(carpeta)
    destino = f"/Game/Motos/{nombre}"
    obj = OBJS / carpeta / "modelo.obj"
    obj.parent.mkdir(parents=True, exist_ok=True)
    conv = convertir(FUENTES / carpeta / "scene.gltf", obj, largo_objetivo=cfg["largo"])
    malla_ruta = f"{destino}/SM_{nombre}"
    if u.herramienta(ASSET, "exists", path=destino):
        u.herramienta(ASSET, "delete", path=destino)
    u.herramienta(SM, "import_file", folder_path=destino, asset_name=f"SM_{nombre}", source_file=str(obj),
                  import_materials=True, import_textures=False, combine_meshes=True)
    malla = {"refPath": f"{malla_ruta}.SM_{nombre}"}

    # Texturas usadas por los materiales, según su función.
    refs = {}
    for m in conv["materiales"]:
        for clave, tipo in (("base_tex", "color"), ("mr_tex", "lineal"), ("normal_tex", "normal"), ("emisivo_tex", "color")):
            uri = m[clave]
            if uri and (uri, tipo) not in refs:
                t_nombre = f"T_{nombre}_{len(refs)}"
                refs[(uri, tipo)] = importar_textura(u, f"{destino}/Texturas", t_nombre,
                                                     FUENTES / carpeta / uri.replace("%20", " "), tipo)
    # Una instancia de M_MotoPBR por material, asignada a su slot.
    slots = u.herramienta(SM, "get_material_slots", mesh=malla)
    for m in conv["materiales"]:
        if m["slot"] not in slots:
            continue
        mi_nombre = f"MI_{nombre}_{m['indice']}"
        mi = u.herramienta(MAT_INST, "create", folder_path=f"{destino}/Materiales", asset_name=mi_nombre, parent=maestro)
        if m["vidrio"]:
            vec = {"FactorColor": VIDRIO["color"]}
            esc = {"FactorMetalico": VIDRIO["metalico"], "FactorRugosidad": VIDRIO["rugosidad"]}
        else:
            vec = {"FactorColor": m["base_color"][:3], "FactorEmisivo": m["emisivo"][:3]}
            esc = {"FactorMetalico": 0.0 if m["sin_luz"] else m["metalico"],
                   "FactorRugosidad": 0.8 if m["sin_luz"] else m["rugosidad"]}
            for clave, tipo, param in (("base_tex", "color", "ColorBase"), ("mr_tex", "lineal", "MetalRugosidad"),
                                       ("normal_tex", "normal", "Normal"), ("emisivo_tex", "color", "Emisivo")):
                if m[clave]:
                    u.herramienta(MAT_INST, "set_texture_parameter", instance=mi, name=param, value=refs[(m[clave], tipo)])
        for k, (r, g, b) in vec.items():
            u.herramienta(MAT_INST, "set_vector_parameter", instance=mi, name=k, value={"r": r, "g": g, "b": b, "a": 1})
        for k, v in esc.items():
            u.herramienta(MAT_INST, "set_scalar_parameter", instance=mi, name=k, value=float(v))
        u.herramienta(SM, "set_material", mesh=malla, slot_name=m["slot"], material=mi)
    # Los materiales planos que creó el importador de OBJ ya no se usan.
    for a in u.herramienta(ASSET, "find_assets", folder_path=destino, name="mat_", recursive=False) or []:
        u.herramienta(ASSET, "delete", path=a)
    u.herramienta(SM, "set_nanite_enabled", mesh=malla, enabled=True)
    u.herramienta(ASSET, "save_assets", asset_paths=[])
    b = u.herramienta(SM, "get_bounds", mesh=malla)
    # El importador de OBJ invierte Y: la huella calculada en el conversor se refleja en Y.
    (hx0, hy0), (hx1, hy1) = conv["huella_suelo_cm"]
    info = dict(cfg, malla=malla_ruta, triangulos=conv["triangulos"], materiales=len(conv["materiales"]),
                vidrios=sum(m["vidrio"] for m in conv["materiales"]),
                min=[b["min"][k] for k in "xyz"], max=[b["max"][k] for k in "xyz"],
                huella_min=[hx0, -hy1], huella_max=[hx1, -hy0], **licencia(carpeta))
    print(f"{carpeta}: {conv['triangulos']} tri, {len(conv['materiales'])} mat ({info['vidrios']} vidrio), "
          f"{len(refs)} texturas, caja {[round(info['max'][i] - info['min'][i]) for i in range(3)]} cm, {info['licencia']}")
    return info


def escribir_creditos(datos):
    """Reescribe la sección "Modelos de moto" de docs/CREDITOS.md con autor, enlace y licencia de cada modelo."""
    ruta = RAIZ / "docs" / "CREDITOS.md"
    texto = ruta.read_text(encoding="utf-8")
    inicio = texto.index("## Modelos de moto")
    filas = ["## Modelos de moto", "",
             "Modelos de Sketchfab descargados por Camilo (zips en `motos_glTF/`, fuera de git). Los CC-BY 4.0 exigen",
             "citar al autor donde se compartan las imágenes o el modelo:", "",
             "| Modelo | Autor | Fuente | Licencia |", "|---|---|---|---|"]
    for carpeta, info in sorted(datos.items(), key=lambda kv: kv[1]["nombre"]):
        lic = info["licencia"].split(" (")[0]
        filas.append(f"| {info['titulo']} | {info['autor'].split(' (')[0]} | [Sketchfab]({info['fuente']}) | {lic} |")
    filas += ["", "Texto de crédito sugerido por Sketchfab: *This work is based on \"<título>\" (<enlace>) by <autor>, "
              "licensed under CC-BY-4.0*.", "",
              "\"Motorbike with decals and windshield\" tiene la licencia estándar de Sketchfab (no Creative Commons): se puede",
              "usar y renderizar, pero no redistribuir el modelo. No publicar el repositorio con ese modelo en `Content/`.", ""]
    ruta.write_text(texto[:inicio] + "\n".join(filas), encoding="utf-8")


def solo_datos(carpetas):
    """Recalcula la huella en el suelo de modelos ya importados (sin tocar Unreal)."""
    datos = json.loads(RUTA_INFO_MODELOS.read_text(encoding="utf-8"))
    for carpeta in carpetas or list(datos):
        obj = OBJS / carpeta / "modelo.obj"
        conv = convertir(FUENTES / carpeta / "scene.gltf", obj, largo_objetivo=MODELOS[carpeta]["largo"])
        (hx0, hy0), (hx1, hy1) = conv["huella_suelo_cm"]
        datos[carpeta].update(huella_min=[hx0, -hy1], huella_max=[hx1, -hy0])
        print(f"{carpeta}: huella en el suelo {hx1 - hx0:.0f} x {hy1 - hy0:.0f} cm "
              f"(caja completa {datos[carpeta]['max'][0] - datos[carpeta]['min'][0]:.0f} x "
              f"{datos[carpeta]['max'][1] - datos[carpeta]['min'][1]:.0f})")
    RUTA_INFO_MODELOS.write_text(json.dumps(datos, indent=1, ensure_ascii=False), encoding="utf-8")
    escribir_creditos(datos)


def main():
    if "--solo-datos" in sys.argv:
        return solo_datos([a for a in sys.argv[1:] if not a.startswith("--")])
    u = Unreal()
    asegurar_basicas(u)
    maestro = material_maestro(u)
    elegidas = sys.argv[1:] or [c for c in MODELOS if (FUENTES / c / "scene.gltf").exists()]
    datos = json.loads(RUTA_INFO_MODELOS.read_text(encoding="utf-8")) if RUTA_INFO_MODELOS.exists() else {}
    for carpeta in elegidas:
        datos[carpeta] = importar(u, carpeta, maestro)
        RUTA_INFO_MODELOS.write_text(json.dumps(datos, indent=1, ensure_ascii=False), encoding="utf-8")
    escribir_creditos(datos)
    print(f"{len(datos)} modelos en {RUTA_INFO_MODELOS}")


if __name__ == "__main__":
    main()
