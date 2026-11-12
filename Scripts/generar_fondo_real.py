"""Fondo real de las cámaras A y C: lo que hay detrás del lote, tal como lo graban las cámaras reales 1 y 3.

Uso (con el editor abierto):
    pipeline\\.venv\\Scripts\\python.exe -I Scripts\\generar_fondo_real.py [--desde-video]

Detrás del lote las cámaras reales ven cosas que el simulador no tenía (2026-11-11): la cámara 1, al Este y al Sur,
un edificio blanco con techo rosado, arbustos y árboles; la 3, al Oeste y al Sur, busetas parqueadas, un carro, un
edificio, setos y árboles, sobre asfalto donde el simulador ponía pasto. En vez de modelarlos, cada cámara tiene un
muro bajo detrás del lote (fuera de la franja de vegetación y detrás de la caseta) con la imagen de fondo de su cámara
real proyectada desde su propio lente: visto desde esa cámara, el muro se ve exactamente como el fondo del video (un
giro de la cámara no cambia nada, porque la proyección sale del mismo punto). Desde otra cámara se vería deformado, así
que cada muro se muestra solo mientras se captura su cámara (capturar_dataset.fondos_reales); fuera de la captura
quedan ocultos.

- Imagen: runs/reales/calibracion/fondo_<cam>.png (mediana del video de las 13:00, calibrar_reales.py) con las motos
  y personas borradas (el detector real las encuentra; si quedaran, serían motos sin etiqueta) y sin la fecha. Se
  guarda en docs/referencias/fondo_real_<cam>.png; sin --desde-video se usa esa.
- Material M_FondoReal: sin iluminación (la imagen ya trae la luz de las 13:00), dividido por la exposición automática
  para que no cambie con ella, por un Brillo que pone clima.py según la franja. No proyecta sombras ni aporta luz.
- Muros: polígono alrededor del lote a MARGEN_MURO del borde (la franja de vegetación es de 3 m), con el lado Oeste
  detrás de la caseta. Cada cámara usa los lados que ve de frente; solo quedan los triángulos que caen en su imagen.
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "pipeline"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import modelo_camara as mc  # noqa: E402
from generar_materiales import Grafo  # noqa: E402
from gltf_a_obj import escribir_obj  # noqa: E402
from layout_parqueadero import build_layout  # noqa: E402
from unreal_mcp import ASSET, MAT_INST, OBJECT, SCENE, SIN_COLISION, Unreal, transform  # noqa: E402

CAMARAS = {"A": "cam1", "C": "cam3"}
VIDEO = RAIZ / "runs" / "reales" / "calibracion"
REFERENCIAS = RAIZ / "docs" / "referencias"
DETECTOR = RAIZ / "runs" / "reales" / "reales_v1" / "weights" / "best.pt"
TRABAJO = RAIZ / "Recursos" / "fondo_real"
CARPETA = "/Game/FondoReal"
CARPETA_OUTLINER = "FondoReal"
MARGEN_MURO = 350            # cm del borde del lote (fuera de la franja de vegetación de 3 m)
X_OESTE = -750               # el lado Oeste va detrás de la caseta (x0 = -623, alero de 40 cm)
ALTO_MAX = 1200              # cm; arriba de la imagen ya no queda nada del muro
PASO_H, PASO_V = 25, 20      # teselado del muro (cm)
SELLO = (0, 0, 430, 36)      # x0, y0, x1, y1 de la fecha y hora de la cámara real (se borra)
DILATAR_DETECCION = 8        # px alrededor de cada moto o persona detectada
BRILLO = 1.0                 # valor por defecto; clima.py lo cambia por escena


def muros():
    """Lados del polígono (a, b, normal hacia adentro) en cm."""
    lx, ly = build_layout()["lote"]
    este, sur, norte = lx + MARGEN_MURO, ly + MARGEN_MURO, -MARGEN_MURO
    return {"este": ((este, norte), (este, sur), (-1, 0)), "sur": ((este, sur), (X_OESTE, sur), (0, -1)),
            "oeste": ((X_OESTE, sur), (X_OESTE, norte), (1, 0))}


def lados_de(cam):
    """Lados que la cámara ve de frente (desde adentro del polígono o mirando hacia su cara interior)."""
    ubic = np.array(mc.pose_real(CAMARAS[cam])[0][:2])
    out = []
    for nombre, (a, b, n) in muros().items():
        if np.dot(np.array(a) - ubic, n) < 0:      # la cámara está del lado de la normal
            out.append(nombre)
    return out


def limpiar(cam, desde_video):
    """Imagen de fondo de la cámara sin motos, personas ni fecha (docs/referencias/fondo_real_<cam>.png)."""
    real = CAMARAS[cam]
    salida = REFERENCIAS / f"fondo_real_{real}.png"
    if not desde_video:
        if not salida.exists():
            sys.exit(f"Falta {salida}: ejecuta con --desde-video")
        return salida
    img = cv2.imread(str(VIDEO / f"fondo_{real}.png"))
    if img is None:
        sys.exit(f"Falta {VIDEO / f'fondo_{real}.png'} (calibrar_reales.py)")
    mascara = np.zeros(img.shape[:2], np.uint8)
    x0, y0, x1, y1 = SELLO
    mascara[y0:y1, x0:x1] = 255
    from ultralytics import YOLO
    for r in YOLO(str(DETECTOR)).predict(img, conf=0.12, imgsz=1280, verbose=False):
        for b in r.boxes.xyxy.cpu().numpy():
            bx0, by0, bx1, by1 = (b + np.array([-1, -1, 1, 1]) * DILATAR_DETECCION).round().astype(int)
            mascara[max(by0, 0):by1, max(bx0, 0):bx1] = 255
    limpio = cv2.inpaint(img, mascara, 9, cv2.INPAINT_TELEA)
    cv2.imwrite(str(salida), limpio)
    cv2.imwrite(str(TRABAJO / f"mascara_{real}.png"), mascara)
    print(f"{real}: borrado {100 * (mascara > 0).mean():.1f} % de la imagen -> {salida.name}")
    return salida


def malla(cam):
    """Trozos del OBJ del muro de la cámara: vértices con UV = su proyección en la imagen final de la cámara real."""
    m = mc.modelo(cam)
    c = m.camara(*mc.pose_real(CAMARAS[cam]))
    ubic = np.asarray(c.c, float)
    trozos = []
    for nombre in lados_de(cam):
        a, b, n = muros()[nombre]
        largo = float(np.hypot(b[0] - a[0], b[1] - a[1]))
        ts = np.linspace(0, 1, int(np.ceil(largo / PASO_H)) + 1)
        zs = np.arange(0, ALTO_MAX + PASO_V, PASO_V, dtype=float)
        tt, zz = np.meshgrid(ts, zs)
        p = np.stack([a[0] + tt * (b[0] - a[0]), a[1] + tt * (b[1] - a[1]), zz], -1).reshape(-1, 3)
        uv, prof = c.proyectar(p)
        uv = m.lente.distorsionar(uv)
        uvn = uv / np.array([mc.ANCHO, mc.ALTO])
        ok = (prof > 50) & np.all((uvn > -0.3) & (uvn < 1.3), 1)
        dentro = np.all((uvn >= 0) & (uvn <= 1), 1)
        nc, nf = len(ts), len(zs)
        idx = []
        for i in range(nf - 1):
            for j in range(nc - 1):
                q = [i * nc + j, i * nc + j + 1, (i + 1) * nc + j + 1, (i + 1) * nc + j]
                if ok[q].all() and dentro[q].any():
                    idx += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
        if not idx:
            continue
        idx = np.array(idx)
        usados = np.unique(idx)
        nuevo = -np.ones(len(p), int)
        nuevo[usados] = np.arange(len(usados))
        idx = nuevo[idx]
        p, uvn = p[usados], uvn[usados]
        normal = np.array([n[0], n[1], 0.0])
        po, no = p * (1, -1, 1), np.tile(normal * (1, -1, 1), (len(p), 1))   # Unreal -> OBJ (mano derecha)
        # Cara hacia la cámara (sentido antihorario visto desde ella, en el marco del OBJ).
        hacia = (ubic * (1, -1, 1))[None, :] - po[idx[:, 0]]
        tri = np.cross(po[idx[:, 1]] - po[idx[:, 0]], po[idx[:, 2]] - po[idx[:, 0]])
        mal = (tri * hacia).sum(1) < 0
        idx[mal] = idx[mal][:, ::-1]
        trozos.append((po, no, uvn, idx))            # UV con v hacia abajo, como la imagen (convención glTF)
        print(f"  {cam} lado {nombre}: {len(idx)} triángulos")
    return {"fondo": trozos}


def material(u):
    g = Grafo(u, "M_FondoReal")
    t = g.nodo("TextureSampleParameter2D", ParameterName="Fondo", Group="Texturas", SamplerType="SAMPLERTYPE_Color",
               Texture={"refPath": "/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture"})
    color = g.op("Multiply", t, g.escalar("Brillo", BRILLO), sa="RGB")
    g.salida(g.op("Divide", color, g.nodo("EyeAdaptation")), "", "MP_EmissiveColor")
    return g.terminar(ShadingModel="MSM_Unlit", bUsedWithInstancedStaticMeshes=False)


def importar(u, cam, imagen, maestro):
    nombre_tex, nombre_sm, nombre_mi = f"T_FondoReal_{cam}", f"SM_FondoReal_{cam}", f"MI_FondoReal_{cam}"
    for n in (nombre_tex, nombre_sm):
        if u.herramienta(ASSET, "exists", path=f"{CARPETA}/{n}"):
            u.herramienta(ASSET, "delete", path=f"{CARPETA}/{n}")
    u.herramienta("editor_toolset.toolsets.texture.TextureTools", "import_file", folder_path=CARPETA,
                  asset_name=nombre_tex, source_file=str(imagen))
    tex = {"refPath": f"{CARPETA}/{nombre_tex}.{nombre_tex}"}
    u.herramienta(OBJECT, "set_properties", instance=tex, values=json.dumps(
        {"CompressionSettings": "TC_Default", "SRGB": True, "MipGenSettings": "TMGS_FromTextureGroup",
         "AddressX": "TA_Clamp", "AddressY": "TA_Clamp"}))
    obj = TRABAJO / f"fondo_real_{cam}.obj"
    tri = escribir_obj(malla(cam), obj, "fondo")
    u.herramienta("editor_toolset.toolsets.static_mesh.StaticMeshTools", "import_file", folder_path=CARPETA,
                  asset_name=nombre_sm, source_file=str(obj), import_materials=True, import_textures=False,
                  combine_meshes=True)
    for a in u.herramienta(ASSET, "find_assets", folder_path=CARPETA, name="mat_", recursive=False) or []:
        u.herramienta(ASSET, "delete", path=a)
    ruta_mi = f"{CARPETA}/{nombre_mi}"
    if not u.herramienta(ASSET, "exists", path=ruta_mi):
        u.herramienta(MAT_INST, "create", folder_path=CARPETA, asset_name=nombre_mi, parent=maestro)
    mi = {"refPath": f"{ruta_mi}.{nombre_mi}"}
    u.herramienta(MAT_INST, "set_texture_parameter", instance=mi, name="Fondo", value=tex)
    malla_ref = {"refPath": f"{CARPETA}/{nombre_sm}.{nombre_sm}"}
    u.herramienta("editor_toolset.toolsets.static_mesh.StaticMeshTools", "set_material", mesh=malla_ref,
                  slot_name="mat_fondo", material=mi)
    u.herramienta(ASSET, "save_assets", asset_paths=[f"{CARPETA}/{n}" for n in (nombre_tex, nombre_sm, nombre_mi)])
    print(f"{cam}: {tri} triángulos, {nombre_sm} con {nombre_mi}")
    return malla_ref


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--desde-video", action="store_true", help="rehace las imágenes limpias desde el video")
    args = ap.parse_args()
    TRABAJO.mkdir(parents=True, exist_ok=True)
    imagenes = {cam: limpiar(cam, args.desde_video) for cam in CAMARAS}
    u = Unreal()
    if u.herramienta(SCENE, "get_current_level") != "/Game/Mapas/Parqueadero":
        sys.exit("Abre /Game/Mapas/Parqueadero en el editor")
    print(f"Borrados {u.borrar_carpeta(CARPETA_OUTLINER)} actores anteriores de '{CARPETA_OUTLINER}'")
    maestro = material(u)
    for cam in CAMARAS:
        malla_ref = importar(u, cam, imagenes[cam], maestro)
        a = u.herramienta(SCENE, "add_to_scene_from_asset", asset_path=malla_ref["refPath"], name=f"FondoReal_{cam}",
                          xform=transform(0, 0, 0))
        u.herramienta(SCENE, "set_actor_folder", actor=a, folder_path=CARPETA_OUTLINER)
        u.herramienta(OBJECT, "set_properties", instance={"refPath": a["refPath"] + ".StaticMeshComponent0"},
                      values=json.dumps({"CastShadow": False, "bAffectDynamicIndirectLighting": False,
                                         "bAffectDistanceFieldLighting": False, "bVisibleInRayTracing": False,
                                         "bVisibleInReflectionCaptures": False, "bReceivesDecals": False,
                                         "BodyInstance": SIN_COLISION, "bVisible": False}))
    u.guardar_y_recargar()
    print("Listo: FondoReal_A y FondoReal_C (ocultos; capturar_dataset los muestra por cámara)")


if __name__ == "__main__":
    main()
