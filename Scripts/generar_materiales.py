"""Materiales realistas del lote: concreto con agregado, pintura amarilla desgastada y topes blancos.

Uso (editor abierto; antes: descargar_recursos.py y calibrar_colores.py):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\generar_materiales.py

1. Importa las texturas CC0 de Recursos/texturas y la foto del tope (docs/referencias/tope.png) a /Game/Texturas.
2. Construye M_Concreto, M_PinturaLinea y M_Tope (se rehacen si ya existen, conservando las referencias).
3. Deja MI_Concreto, MI_LineaAmarilla y MI_Tope (las que usa el lote) como instancias de esos materiales,
   con los tintes de Scripts/datos/tintes.json (medidos sobre la foto real del parqueadero).

Todos tienen el parámetro "Humedad" (0 = seco, 1 = mojado) para la lluvia de la fase 4. El concreto y las líneas
tienen además "Charcos" (0 = ninguno, 1 = ~25 % del piso con agua): charcos en sitios fijos (las depresiones de
T_Charcos, un relieve de ruido fractal que se repite cada 30 m) que crecen con la lluvia; donde hay agua el piso
queda oscuro, liso y espejado, y alrededor hay una orilla mojada.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from unreal_mcp import ASSET, CARPETA_MATERIALES, MAT_INST, MATERIAL, OBJECT, Unreal  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
TEX_LOCAL = RAIZ / "Recursos" / "texturas"
CARPETA_TEX = "/Game/Texturas"
TEXTURAS = {   # asset: (archivo, tipo)
    # Concreto sintetizado a partir de la foto real (generar_textura_concreto.py).
    "T_Concreto_Color": (TEX_LOCAL / "concreto_lote" / "color.png", "color"),
    "T_Concreto_Normal": (TEX_LOCAL / "concreto_lote" / "normal_dx.png", "normal"),
    "T_Concreto_Rugosidad": (TEX_LOCAL / "concreto_lote" / "rugosidad.png", "lineal"),
    "T_Desgaste_Pintura": (TEX_LOCAL / "concrete_floor_painted" / "color.jpg", "lineal"),
    "T_Pintura_Color": (TEX_LOCAL / "Paint006" / "color.jpg", "color"),
    "T_Pintura_Normal": (TEX_LOCAL / "Paint006" / "normal_dx.jpg", "normal"),
    "T_Pintura_Rugosidad": (TEX_LOCAL / "Paint006" / "rugosidad.jpg", "lineal"),
    "T_TopeConcreto_Color": (TEX_LOCAL / "Concrete046" / "color.jpg", "color"),
    "T_TopeConcreto_Normal": (TEX_LOCAL / "Concrete046" / "normal_dx.jpg", "normal"),
    "T_TopeConcreto_Rugosidad": (TEX_LOCAL / "Concrete046" / "rugosidad.jpg", "lineal"),
    "T_Tope_Foto": (RAIZ / "docs" / "referencias" / "tope.png", "color"),
    "T_Charcos": (TEX_LOCAL / "charcos" / "relieve.png", "lineal"),      # generar_relieve_charcos()
    "T_Asfalto_Color": (TEX_LOCAL / "asfalto" / "color.png", "color"),   # generar_textura_asfalto()
    "T_Asfalto_Normal": (TEX_LOCAL / "asfalto" / "normal_dx.png", "normal"),
    "T_Asfalto_Rugosidad": (TEX_LOCAL / "asfalto" / "rugosidad.png", "lineal"),
}
SAMPLER = {"color": "SAMPLERTYPE_Color", "normal": "SAMPLERTYPE_Normal", "lineal": "SAMPLERTYPE_LinearColor"}

# Escalas (cm por repetición de la textura) y parámetros por defecto
TAMANO_CONCRETO = 200          # gravel_embedded_concrete mide 2 x 2 m
TAMANO_MACRO = 1700            # variación de tono a gran escala para que no se note la repetición
MACRO_RANGO = (0.88, 1.12)
TAMANO_PINTURA = 100
TAMANO_DESGASTE = 150
DESGASTE_UMBRAL = 0.40         # luminancia de T_Desgaste_Pintura sobre la que se ve concreto (~15 % de la línea)
TOPE_TILING_COSTADOS = 0.25    # los costados del tope (≤ 60 cm) usan un cuarto de Concrete046 (2,4 m)
TOPE_FOTO_GIRADA = False       # True si la foto queda a lo ancho del tope en vez de a lo largo
ALBEDO_CONCRETO = 0.8          # la foto de celular aclara los medios tonos: el concreto real refleja ~35 %
HUMEDAD_OSCURECE = 0.6         # color x 0,6 con Humedad = 1
HUMEDAD_RUGOSIDAD = 0.25       # rugosidad x 0,25 con Humedad = 1
TAMANO_CHARCOS = 3000          # cm que cubre una repetición del relieve de los charcos
CHARCOS_AREA_MAX = 0.25        # fracción del piso con agua con Charcos = 1
CHARCOS_COLOR = 0.35           # el agua oscurece el piso (casi todo lo que se ve es reflejo)
CHARCOS_RUGOSIDAD = 0.03
CHARCOS_ORILLA = 0.10          # ancho de la orilla mojada (en unidades del relieve)
TAMANO_ASFALTO = 300           # cm que cubre una repetición de la textura del asfalto
TAMANO_MACRO_ASFALTO = 4500    # variación de tono a gran escala (reutiliza T_Charcos, que se repite cada 30 m)
MACRO_ASFALTO = (0.8, 1.15)


def lineal(c):
    c = np.asarray(c, float) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


class Grafo:
    """Construye el grafo de un material con las herramientas del MCP."""

    def __init__(self, u, nombre):
        self.u = u
        ruta = f"{CARPETA_MATERIALES}/{nombre}"
        if u.herramienta(ASSET, "exists", path=ruta):
            self.m = {"refPath": f"{ruta}.{nombre}"}
            for e in u.herramienta(MATERIAL, "get_expressions", material_or_function=self.m) or []:
                u.herramienta(MATERIAL, "delete_expression", material_or_function=self.m, expression=e)
        else:
            self.m = u.herramienta(MATERIAL, "create_material", folder_path=CARPETA_MATERIALES, asset_name=nombre)
        self.ruta = ruta
        self.y = 0

    def nodo(self, clase, x=-600, **props):
        self.y += 120
        e = self.u.herramienta(MATERIAL, "add_expression", material_or_function=self.m,
                               expression_class={"refPath": f"/Script/Engine.MaterialExpression{clase}"}, x=x, y=self.y)
        if props:
            self.u.herramienta(OBJECT, "set_properties", instance=e, values=json.dumps(props))
        return e

    def unir(self, desde, salida, hacia, entrada):
        self.u.herramienta(MATERIAL, "connect_expressions", from_expression=desde, from_output_name=salida,
                           to_expression=hacia, to_input_name=entrada)

    def op(self, clase, a, b, sa="", sb="", **props):
        """Nodo de dos entradas (A, B) conectado a (a, salida sa) y (b, salida sb)."""
        e = self.nodo(clase, **props)
        self.unir(a, sa, e, "A")
        self.unir(b, sb, e, "B")
        return e

    def escalar(self, nombre, valor, grupo="Parametros"):
        return self.nodo("ScalarParameter", ParameterName=nombre, DefaultValue=valor, Group=grupo)

    def vector(self, nombre, rgb, grupo="Parametros"):
        r, g, b = rgb
        return self.nodo("VectorParameter", ParameterName=nombre, DefaultValue={"r": r, "g": g, "b": b, "a": 1},
                         Group=grupo)

    def textura(self, nombre_param, asset, uvs=None, salida_uv=""):
        tipo = TEXTURAS[asset][1]
        e = self.nodo("TextureSampleParameter2D", ParameterName=nombre_param, Group="Texturas",
                      Texture={"refPath": f"{CARPETA_TEX}/{asset}.{asset}"}, SamplerType=SAMPLER[tipo])
        if uvs is not None:
            self.unir(uvs, salida_uv, e, "UVs")
        return e

    def uv_mundo(self, nombre_tamano, tamano):
        wp = self.nodo("WorldPosition")
        return self.op("Divide", wp, self.escalar(nombre_tamano, tamano, "Escala"), sa="XY")

    def salida(self, desde, salida, propiedad):
        self.u.herramienta(MATERIAL, "connect_to_output", expression=desde, output_name=salida,
                           material_property=propiedad)

    def humedad(self, color, rugosidad, sal_color="", sal_rug=""):
        """Oscurece el color y baja la rugosidad según el parámetro Humedad."""
        h = self.escalar("Humedad", 0.0, "Clima")
        f_col = self.nodo("LinearInterpolate", ConstA=1.0, ConstB=HUMEDAD_OSCURECE)
        self.unir(h, "", f_col, "Alpha")
        f_rug = self.nodo("LinearInterpolate", ConstA=1.0, ConstB=HUMEDAD_RUGOSIDAD)
        self.unir(h, "", f_rug, "Alpha")
        return self.op("Multiply", color, f_col, sa=sal_color), self.op("Multiply", rugosidad, f_rug, sa=sal_rug)

    def charcos(self, color, rugosidad, normal, sal_color="", sal_rug="", sal_nor=""):
        """Agua en las depresiones de T_Charcos según el parámetro Charcos. Devuelve (color, rugosidad, normal)."""
        nivel = self.escalar("Charcos", 0.0, "Clima")
        relieve = self.textura("RelieveCharcos", "T_Charcos", self.uv_mundo("TamanoCharcos", TAMANO_CHARCOS))
        # Profundidad uniforme en [0, 1] (el relieve está ecualizado): hay agua donde supera el umbral.
        umbral = self.nodo("LinearInterpolate", ConstA=1.02, ConstB=1 - CHARCOS_AREA_MAX)
        self.unir(nivel, "", umbral, "Alpha")
        prof = self.nodo("OneMinus")
        self.unir(relieve, "R", prof, "None")
        agua = self.nodo("SmoothStep")
        self.unir(self.op("Subtract", umbral, self.nodo("Constant", R=0.015)), "", agua, "Min")
        self.unir(self.op("Add", umbral, self.nodo("Constant", R=0.015)), "", agua, "Max")
        self.unir(prof, "", agua, "Value")
        orilla = self.nodo("SmoothStep")
        self.unir(self.op("Subtract", umbral, self.nodo("Constant", R=CHARCOS_ORILLA)), "", orilla, "Min")
        self.unir(umbral, "", orilla, "Max")
        self.unir(prof, "", orilla, "Value")
        f_orilla = self.nodo("LinearInterpolate", ConstA=1.0, ConstB=HUMEDAD_OSCURECE)
        self.unir(orilla, "", f_orilla, "Alpha")
        f_agua = self.nodo("LinearInterpolate", ConstA=1.0, ConstB=CHARCOS_COLOR)
        self.unir(agua, "", f_agua, "Alpha")
        color = self.op("Multiply", self.op("Multiply", color, f_orilla, sa=sal_color), f_agua)
        rug = self.nodo("LinearInterpolate")
        self.unir(rugosidad, sal_rug, rug, "A")
        self.unir(self.nodo("Constant", R=CHARCOS_RUGOSIDAD), "", rug, "B")
        self.unir(agua, "", rug, "Alpha")
        nor = self.nodo("LinearInterpolate")
        self.unir(normal, sal_nor, nor, "A")
        self.unir(self.nodo("Constant3Vector", Constant={"r": 0, "g": 0, "b": 1, "a": 1}), "", nor, "B")
        self.unir(agua, "", nor, "Alpha")
        return color, rug, nor

    def terminar(self, **props_material):
        props = {"bUsedWithInstancedStaticMeshes": True, **props_material}
        self.u.herramienta(OBJECT, "set_properties", instance=self.m, values=json.dumps(props))
        self.u.herramienta(MATERIAL, "layout_expressions", material_or_function=self.m)
        self.u.herramienta(MATERIAL, "recompile", material_or_function=self.m)
        self.u.herramienta(ASSET, "save_assets", asset_paths=[self.ruta])
        return self.m


def generar_relieve_charcos(lado=2048, semilla=5):
    """Relieve de los charcos: ruido fractal periódico (espectro 1/f^2,4, se repite sin costuras), ecualizado para
    que la fracción con agua sea igual al umbral."""
    archivo = TEXTURAS["T_Charcos"][0]
    if archivo.exists():
        return
    rng = np.random.default_rng(semilla)
    f = np.fft.fftfreq(lado)
    k = np.hypot(*np.meshgrid(f, f))
    k[0, 0] = 1.0
    espectro = (rng.normal(size=(lado, lado)) + 1j * rng.normal(size=(lado, lado))) / k ** 2.4
    espectro[k > 0.08] *= np.exp(-((k[k > 0.08] - 0.08) / 0.03) ** 2)       # sin detalle fino: bordes suaves
    campo = np.real(np.fft.ifft2(espectro))
    rango = campo.ravel().argsort().argsort().reshape(campo.shape) / (campo.size - 1)
    archivo.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(archivo), np.round(rango * 255).astype(np.uint8))


def generar_textura_asfalto(lado=2048, semilla=9):
    """Asfalto sintético y periódico: piedras claras de ~1,5 cm metidas en betún oscuro, sin variación a gran escala
    (por eso no se le nota la repetición). Color, normal DirectX y rugosidad en Recursos/texturas/asfalto/."""
    carpeta = TEXTURAS["T_Asfalto_Color"][0].parent
    if (carpeta / "rugosidad.png").exists():
        return
    rng = np.random.default_rng(semilla)
    f = np.fft.fftfreq(lado)
    k = np.hypot(*np.meshgrid(f, f))

    def banda(periodo_px, ancho):
        campo = np.real(np.fft.ifft2((rng.normal(size=(lado, lado)) + 1j * rng.normal(size=(lado, lado)))
                                     * np.exp(-((k - 1 / periodo_px) / (ancho / periodo_px)) ** 2)))
        return campo / campo.std()

    piedras = banda(13, 0.45)                      # 1,46 mm/px: piedras de ~1,5-2 cm
    fino = banda(4, 0.5)
    tono = banda(26, 0.6)                          # cada piedra con su gris
    mascara = np.clip((piedras - 0.25) / 0.7, 0, 1)
    gris = 40 + mascara * (46 + 20 * np.clip(tono, -1.2, 1.5)) + 5 * fino
    color = np.clip(np.dstack([gris * 0.98, gris * 0.99, gris * 1.02]), 0, 255).astype(np.uint8)
    alto = np.clip(piedras, -0.3, 2.2) + 0.25 * fino
    dx = (np.roll(alto, -1, 1) - np.roll(alto, 1, 1)) * 1.1
    dy = (np.roll(alto, -1, 0) - np.roll(alto, 1, 0)) * 1.1
    n = np.dstack([-dx, -dy, np.ones_like(dx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    normal = np.clip((n * 0.5 + 0.5) * 255, 0, 255).astype(np.uint8)
    rugosidad = np.clip((0.62 + 0.25 * mascara + 0.04 * fino) * 255, 0, 255).astype(np.uint8)
    carpeta.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(carpeta / "color.png"), color)
    cv2.imwrite(str(carpeta / "normal_dx.png"), normal[..., ::-1])
    cv2.imwrite(str(carpeta / "rugosidad.png"), rugosidad)


def importar_texturas(u, forzar=False, solo=None):
    for asset, (archivo, tipo) in TEXTURAS.items():
        if solo and asset not in solo:
            continue
        if not archivo.exists():
            sys.exit(f"Falta {archivo}: ejecuta descargar_recursos.py y calibrar_colores.py")
        ruta = f"{CARPETA_TEX}/{asset}"
        existe = u.herramienta(ASSET, "exists", path=ruta)
        if forzar and existe:
            # import_file no sobrescribe: se borra la textura vieja (los grafos que la usaban ya se vaciaron).
            if not u.herramienta(ASSET, "delete", path=ruta):
                sys.exit(f"No se pudo borrar {ruta} para reimportarla")
            existe = False
        if not existe:
            u.herramienta("editor_toolset.toolsets.texture.TextureTools", "import_file", folder_path=CARPETA_TEX,
                          asset_name=asset, source_file=str(archivo))
        ref = {"refPath": f"{ruta}.{asset}"}
        # Los PNG se importan como TC_EditorIcon sin mipmaps, que altera los colores en los materiales:
        # se fija siempre la compresión, los mipmaps y el sRGB según el tipo de mapa.
        props = {"color": {"CompressionSettings": "TC_Default", "SRGB": True},
                 "normal": {"CompressionSettings": "TC_Normalmap", "SRGB": False},
                 "lineal": {"CompressionSettings": "TC_Default", "SRGB": False}}[tipo]
        props["MipGenSettings"] = "TMGS_FromTextureGroup"
        u.herramienta(OBJECT, "set_properties", instance=ref, values=json.dumps(props))
    u.herramienta(ASSET, "save_assets", asset_paths=[f"{CARPETA_TEX}/{a}" for a in (solo or TEXTURAS)])
    print(f"Texturas importadas: {len(solo or TEXTURAS)}")


def material_concreto(u, tinte):
    g = Grafo(u, "M_Concreto")
    uv = g.uv_mundo("TamanoTextura", TAMANO_CONCRETO)
    col = g.textura("Color", "T_Concreto_Color", uv)
    rug = g.textura("Rugosidad", "T_Concreto_Rugosidad", uv)
    nor = g.textura("Normal", "T_Concreto_Normal", uv)
    # Variación de tono a gran escala: la misma textura muy ampliada, desaturada, entre MACRO_RANGO.
    uv_macro = g.uv_mundo("TamanoMacro", TAMANO_MACRO)
    macro = g.textura("ColorMacro", "T_Concreto_Color", uv_macro)
    gris = g.nodo("Desaturation")
    g.unir(macro, "RGB", gris, "None")
    var = g.nodo("LinearInterpolate", ConstA=MACRO_RANGO[0], ConstB=MACRO_RANGO[1])
    g.unir(gris, "", var, "Alpha")
    base = g.op("Multiply", g.op("Multiply", col, g.vector("Tinte", tinte), sa="RGB"), var)
    color, rugosidad = g.humedad(base, rug, sal_rug="R")
    color, rugosidad, normal = g.charcos(color, rugosidad, nor, sal_nor="RGB")
    g.salida(color, "", "MP_BaseColor")
    g.salida(rugosidad, "", "MP_Roughness")
    g.salida(normal, "", "MP_Normal")
    return g.terminar()


def material_asfalto(u):
    g = Grafo(u, "M_Asfalto")
    uv = g.uv_mundo("TamanoTextura", TAMANO_ASFALTO)
    col = g.textura("Color", "T_Asfalto_Color", uv)
    rug = g.textura("Rugosidad", "T_Asfalto_Rugosidad", uv)
    nor = g.textura("Normal", "T_Asfalto_Normal", uv)
    macro = g.textura("TonoMacro", "T_Charcos", g.uv_mundo("TamanoMacro", TAMANO_MACRO_ASFALTO))
    var = g.nodo("LinearInterpolate", ConstA=MACRO_ASFALTO[0], ConstB=MACRO_ASFALTO[1])
    g.unir(macro, "R", var, "Alpha")
    color, rugosidad = g.humedad(g.op("Multiply", col, var, sa="RGB"), rug, sal_rug="R")
    color, rugosidad, normal = g.charcos(color, rugosidad, nor, sal_nor="RGB")
    g.salida(color, "", "MP_BaseColor")
    g.salida(rugosidad, "", "MP_Roughness")
    g.salida(normal, "", "MP_Normal")
    return g.terminar()


def material_pintura(u, color_objetivo, norm_detalle):
    g = Grafo(u, "M_PinturaLinea")
    uv = g.uv_mundo("TamanoTextura", TAMANO_PINTURA)
    col = g.textura("Color", "T_Pintura_Color", uv)
    rug = g.textura("Rugosidad", "T_Pintura_Rugosidad", uv)
    nor = g.textura("Normal", "T_Pintura_Normal", uv)
    # La textura solo aporta detalle de luminancia; el color sale de la foto.
    detalle = g.nodo("Desaturation")
    g.unir(col, "RGB", detalle, "None")
    base = g.op("Multiply", g.op("Multiply", detalle, g.escalar("NormalizarDetalle", norm_detalle)),
                g.vector("ColorPintura", color_objetivo))
    # Desgaste: donde la máscara es clara (concreto descubierto) la pintura desaparece (material masked).
    uv_d = g.uv_mundo("TamanoDesgaste", TAMANO_DESGASTE)
    mask_tex = g.textura("Desgaste", "T_Desgaste_Pintura", uv_d)
    lum = g.nodo("Desaturation")
    g.unir(mask_tex, "RGB", lum, "None")
    umbral = g.escalar("UmbralDesgaste", DESGASTE_UMBRAL)
    paso = g.nodo("SmoothStep")
    g.unir(g.op("Subtract", umbral, g.nodo("Constant", R=0.03)), "", paso, "Min")
    g.unir(g.op("Add", umbral, g.nodo("Constant", R=0.03)), "", paso, "Max")
    g.unir(lum, "", paso, "Value")
    opacidad = g.nodo("OneMinus")
    g.unir(paso, "", opacidad, "None")
    color, rugosidad = g.humedad(base, rug, sal_rug="R")
    color, rugosidad, normal = g.charcos(color, rugosidad, nor, sal_nor="RGB")
    g.salida(color, "", "MP_BaseColor")
    g.salida(rugosidad, "", "MP_Roughness")
    g.salida(normal, "", "MP_Normal")
    g.salida(opacidad, "", "MP_OpacityMask")
    return g.terminar(BlendMode="BLEND_Masked", OpacityMaskClipValue=0.5)


def material_tope(u, tinte_costados):
    g = Grafo(u, "M_Tope")
    # Cara superior: la foto real del tope con las UV del cubo (0..1 por cara).
    uv = g.nodo("TextureCoordinate")
    if TOPE_FOTO_GIRADA:
        # ComponentMask trae R y G activados por defecto: siempre se fijan los cuatro canales.
        u_c = g.nodo("ComponentMask", R=True, G=False, B=False, A=False)
        v_c = g.nodo("ComponentMask", R=False, G=True, B=False, A=False)
        g.unir(uv, "", u_c, "None")
        g.unir(uv, "", v_c, "None")
        uv = g.op("AppendVector", v_c, u_c)
    foto = g.textura("FotoSuperior", "T_Tope_Foto", uv)
    # Costados: concreto blanco con una fracción de la textura.
    uv_c = g.nodo("TextureCoordinate", UTiling=TOPE_TILING_COSTADOS, VTiling=TOPE_TILING_COSTADOS)
    col_c = g.textura("ColorCostados", "T_TopeConcreto_Color", uv_c)
    rug = g.textura("Rugosidad", "T_TopeConcreto_Rugosidad", uv_c)
    nor = g.textura("Normal", "T_TopeConcreto_Normal", uv_c)
    costados = g.op("Multiply", col_c, g.vector("TinteCostados", tinte_costados), sa="RGB")
    # Máscara "mira hacia arriba" con la normal en mundo.
    normal_ws = g.nodo("VertexNormalWS")
    z = g.nodo("ComponentMask", R=False, G=False, B=True, A=False)
    g.unir(normal_ws, "", z, "None")
    arriba = g.nodo("SmoothStep", ConstMin=0.5, ConstMax=0.9)
    g.unir(z, "", arriba, "Value")
    base = g.nodo("LinearInterpolate")
    g.unir(costados, "", base, "A")
    g.unir(foto, "RGB", base, "B")
    g.unir(arriba, "", base, "Alpha")
    color, rugosidad = g.humedad(base, rug, sal_rug="R")
    g.salida(color, "", "MP_BaseColor")
    g.salida(rugosidad, "", "MP_Roughness")
    g.salida(nor, "RGB", "MP_Normal")
    return g.terminar()


def instancia(u, nombre, padre, vectores=None, escalares=None):
    ruta = f"{CARPETA_MATERIALES}/{nombre}"
    if u.herramienta(ASSET, "exists", path=ruta):
        mi = {"refPath": f"{ruta}.{nombre}"}
        u.herramienta(MAT_INST, "clear_parameters", instance=mi)
        u.herramienta(MAT_INST, "set_parent", instance=mi, parent=padre)
    else:
        mi = u.herramienta(MAT_INST, "create", folder_path=CARPETA_MATERIALES, asset_name=nombre, parent=padre)
    for k, (r, g, b) in (vectores or {}).items():
        u.herramienta(MAT_INST, "set_vector_parameter", instance=mi, name=k, value={"r": r, "g": g, "b": b, "a": 1})
    for k, v in (escalares or {}).items():
        u.herramienta(MAT_INST, "set_scalar_parameter", instance=mi, name=k, value=v)
    u.herramienta(ASSET, "save_assets", asset_paths=[ruta])
    return mi


def materiales_lote(u, construir=True, reimportar=False):
    """Asegura las instancias del lote y devuelve {nombre: ref}. Con construir=False solo las busca."""
    if not construir:
        return {n: {"refPath": f"{CARPETA_MATERIALES}/{n}.{n}"} for n in ("MI_Concreto", "MI_LineaAmarilla", "MI_Tope")}
    tintes = json.loads((RAIZ / "Scripts" / "datos" / "tintes.json").read_text(encoding="utf-8"))
    if reimportar:
        for nombre in ("M_Concreto", "M_PinturaLinea", "M_Tope"):   # quita las referencias a las texturas viejas
            if u.herramienta(ASSET, "exists", path=f"{CARPETA_MATERIALES}/{nombre}"):
                Grafo(u, nombre).terminar()
    generar_relieve_charcos()
    importar_texturas(u, forzar=reimportar)
    m_conc = material_concreto(u, [f * ALBEDO_CONCRETO for f in tintes["concreto"]["factor_lineal"]])
    color_pintura = [round(float(v), 4) for v in lineal(tintes["pintura"]["color_foto_srgb"])]
    img = cv2.resize(cv2.imread(str(TEXTURAS["T_Pintura_Color"][0])), (512, 512)).astype(float)
    lum = (lineal(img[..., ::-1]) @ np.array([0.3, 0.59, 0.11])).mean()   # pesos de Desaturation
    m_pint = material_pintura(u, color_pintura, round(float(1 / lum), 4))
    m_tope = material_tope(u, tintes["tope"]["factor_lineal"])
    print("Materiales: M_Concreto, M_PinturaLinea, M_Tope")
    return {
        "MI_Concreto": instancia(u, "MI_Concreto", m_conc),
        "MI_LineaAmarilla": instancia(u, "MI_LineaAmarilla", m_pint),
        "MI_Tope": instancia(u, "MI_Tope", m_tope),
    }


if __name__ == "__main__":
    print("Instancias:", ", ".join(materiales_lote(Unreal(), reimportar="--reimportar" in sys.argv)))
