"""Cliente del servidor MCP de Unreal (unreal-mcp) para los scripts de construcción y verificación.

Habla con el editor por HTTP (http://127.0.0.1:8000/mcp) con las mismas herramientas que expone el MCP.
No usa el Python del editor: las operaciones en lote se agrupan con el ProgrammaticToolset
(execute_tool_script), que solo encadena herramientas del MCP.

Requisitos: editor abierto con el proyecto y el servidor MCP activo (ver CLAUDE.md).
"""
import base64
import json
import urllib.request

URL = "http://127.0.0.1:8000/mcp"
NIVEL = "/Game/Mapas/Parqueadero"
PREFIJO_NIVEL = NIVEL + ".Parqueadero:PersistentLevel."

SCENE = "editor_toolset.toolsets.scene.SceneTools"
ACTOR = "editor_toolset.toolsets.actor.ActorTools"
OBJECT = "editor_toolset.toolsets.object.ObjectTools"
ASSET = "editor_toolset.toolsets.asset.AssetTools"
MATERIAL = "editor_toolset.toolsets.material.MaterialTools"
MAT_INST = "editor_toolset.toolsets.material_instance.MaterialInstanceTools"
EDITOR = "EditorToolset.EditorAppToolset"
PROGRAM = "editor_toolset.toolsets.programmatic.ProgrammaticToolset"

MALLA_CUBO = "/Engine/BasicShapes/Cube.Cube"          # 100 x 100 x 100, pivote en el centro
MALLA_PLANO = "/Engine/BasicShapes/Plane.Plane"       # 100 x 100 en XY, normal +Z
MALLA_CILINDRO = "/Engine/BasicShapes/Cylinder.Cylinder"  # Ø 100, alto 100, pivote en el centro
MALLA_ESFERA = "/Engine/BasicShapes/Sphere.Sphere"    # Ø 100, pivote en el centro

CARPETA_MATERIALES = "/Game/Materiales"
MATERIAL_BASE = CARPETA_MATERIALES + "/M_Base.M_Base"


class ErrorUnreal(RuntimeError):
    pass


class Unreal:
    """Sesión MCP con el editor."""

    def __init__(self, url=URL, timeout=900):
        self.url = url
        self.timeout = timeout
        self._id = 0
        self._sesion = None
        self._rpc("initialize", {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "scripts-parqueadero", "version": "1.0"},
        })
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"}, notificacion=True)

    # --- transporte -------------------------------------------------------------------------
    def _post(self, carga, notificacion=False):
        cabeceras = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if self._sesion:
            cabeceras["Mcp-Session-Id"] = self._sesion
        req = urllib.request.Request(self.url, data=json.dumps(carga).encode(), headers=cabeceras, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            self._sesion = resp.headers.get("Mcp-Session-Id") or self._sesion
            cuerpo = resp.read().decode("utf-8", "replace")
            tipo = resp.headers.get("Content-Type", "")
        if notificacion or not cuerpo.strip():
            return None
        if "text/event-stream" in tipo:
            cuerpo = [l[5:].strip() for l in cuerpo.splitlines() if l.startswith("data:")][-1]
        return json.loads(cuerpo)

    def _rpc(self, metodo, params):
        self._id += 1
        res = self._post({"jsonrpc": "2.0", "id": self._id, "method": metodo, "params": params})
        if "error" in res:
            raise ErrorUnreal(f"{metodo}: {res['error']}")
        return res["result"]

    # --- herramientas -----------------------------------------------------------------------
    def herramienta(self, toolset, nombre, **args):
        """Llama una herramienta de un toolset y devuelve su returnValue."""
        r = self._rpc("tools/call", {"name": "call_tool", "arguments": {
            "toolset_name": toolset, "tool_name": nombre, "arguments": args}})
        texto = r["content"][0].get("text", "") if r.get("content") else ""
        if r.get("isError"):
            raise ErrorUnreal(f"{toolset}.{nombre}: {texto[:3000]}")
        return json.loads(texto).get("returnValue") if texto else None

    def script(self, codigo):
        """Ejecuta un script del ProgrammaticToolset y devuelve el dict que retorna su run()."""
        return json.loads(self.herramienta(PROGRAM, "execute_tool_script", script=codigo))

    def lote(self, llamadas, tam=200):
        """Ejecuta llamadas independientes [(nombre_completo_herramienta, args), ...] en lotes."""
        resultados = []
        for i in range(0, len(llamadas), tam):
            codigo = (
                "import json\n"
                f"LLAMADAS = json.loads({json.dumps(json.dumps(llamadas[i:i + tam]))})\n"
                "def run():\n"
                "    return {'res': [execute_tool(n, json.dumps(a))['returnValue'] for n, a in LLAMADAS]}\n"
            )
            resultados += self.script(codigo)["res"]
        return resultados

    # --- utilidades del nivel ---------------------------------------------------------------
    def actores_en_carpeta(self, carpeta):
        """Actores de una carpeta del Outliner y sus subcarpetas ([] si la carpeta no existe)."""
        if carpeta not in (self.herramienta(SCENE, "get_folders") or []):
            return []
        return self.herramienta(SCENE, "get_actors_in_folder", folder_path=carpeta, recursive=True) or []

    def borrar_carpeta(self, carpeta):
        """Borra todos los actores de una carpeta del Outliner (y sus subcarpetas)."""
        refs = self.actores_en_carpeta(carpeta)
        self.lote([(f"{SCENE}.remove_from_scene", {"actor": r}) for r in refs])
        return len(refs)

    def guardar_y_recargar(self):
        """Guarda el nivel y lo vuelve a abrir. Hace falta para que los ISM editados por propiedades se redibujen."""
        if not self.herramienta(ASSET, "save_assets", asset_paths=[NIVEL]):
            raise ErrorUnreal("No se pudo guardar " + NIVEL)
        self.herramienta(SCENE, "load_level", level_path=NIVEL)
        actual = self.herramienta(SCENE, "get_current_level")
        if actual != NIVEL:
            raise ErrorUnreal(f"Nivel abierto inesperado: {actual}")

    def capturar(self, ruta, ubicacion=None, rotacion=None, ancho=1280, aspecto=None):
        """Captura el visor (desde una pose opcional) y la guarda como PNG redimensionada a `ancho`.

        `aspecto` lleva la imagen a esa relación ancho/alto sin tocar el FOV horizontal del visor (90°): si
        la imagen es más alta, recorta arriba y abajo (queda exactamente la vista de una cámara 16:9 con FOV
        horizontal de 90°); si es más ancha, agrega franjas negras arriba y abajo donde el visor no llega.
        """
        import cv2
        import numpy as np

        args = {"annotations": {"gridSpacing": 0, "gridExtent": 0, "gridHeight": 0, "maxLabelDistance": 0,
                                "classFilter": {"refPath": "/Script/Engine.Actor"}, "maxLabels": 0},
                "bShowUI": False}
        if ubicacion is not None:
            args["captureTransform"] = {
                "location": dict(zip("xyz", ubicacion)),
                "rotation": dict(zip(("pitch", "yaw", "roll"), rotacion)),
            }
        rv = self.herramienta(EDITOR, "CaptureViewport", **args)
        img = cv2.imdecode(np.frombuffer(base64.b64decode(rv["image"]["data"]), np.uint8), cv2.IMREAD_COLOR)
        h, w = img.shape[:2]
        if aspecto and abs(w / h - aspecto) > 1e-3:
            if w / h < aspecto:
                nh = round(w / aspecto)
                img = img[(h - nh) // 2:(h - nh) // 2 + nh]
            else:
                nh = round(w / aspecto)
                arriba = (nh - h) // 2
                img = cv2.copyMakeBorder(img, arriba, nh - h - arriba, 0, 0, cv2.BORDER_CONSTANT, value=(0, 0, 0))
                print(f"Aviso: el visor ({w}x{h}) es más ancho que {aspecto:.3f}: franjas negras de {arriba} px "
                      "arriba y abajo (falta esa parte del FOV vertical)")
        if ancho and img.shape[1] != ancho:
            img = cv2.resize(img, (ancho, round(img.shape[0] * ancho / img.shape[1])), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(ruta), img)
        return {k: rv[k] for k in ("cameraLocation", "cameraRotation", "cameraFOV")}


# --- materiales ----------------------------------------------------------------------------
def hex_a_lineal(hex_rgb):
    """Color sRGB '#RRGGBB' a color lineal {r, g, b, a} (lo que esperan los parámetros de material)."""
    def canal(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    h = hex_rgb.lstrip("#")
    r, g, b = (canal(int(h[i:i + 2], 16)) for i in (0, 2, 4))
    return {"r": round(r, 5), "g": round(g, 5), "b": round(b, 5), "a": 1.0}


def asegurar_materiales(u, especificacion):
    """Crea M_Base (Color + Rugosidad) si falta, y una instancia por entrada {nombre: (hex, rugosidad)}.

    Devuelve {nombre: ref} de las instancias. Si ya existen, solo actualiza sus parámetros.
    """
    if not u.herramienta(ASSET, "exists", path=MATERIAL_BASE.split(".")[0]):
        m = u.herramienta(MATERIAL, "create_material", folder_path=CARPETA_MATERIALES, asset_name="M_Base")
        clase = "/Script/Engine.MaterialExpression{}Parameter"
        col = u.herramienta(MATERIAL, "add_expression", material_or_function=m,
                            expression_class={"refPath": clase.format("Vector")}, x=-400, y=0)
        rug = u.herramienta(MATERIAL, "add_expression", material_or_function=m,
                            expression_class={"refPath": clase.format("Scalar")}, x=-400, y=250)
        u.herramienta(OBJECT, "set_properties", instance=col, values=json.dumps(
            {"ParameterName": "Color", "DefaultValue": {"r": 0.5, "g": 0.5, "b": 0.5, "a": 1}}))
        u.herramienta(OBJECT, "set_properties", instance=rug, values=json.dumps(
            {"ParameterName": "Rugosidad", "DefaultValue": 0.8}))
        u.herramienta(MATERIAL, "connect_to_output", expression=col, output_name="RGB", material_property="MP_BaseColor")
        u.herramienta(MATERIAL, "connect_to_output", expression=rug, output_name="", material_property="MP_Roughness")
        u.herramienta(MATERIAL, "recompile", material_or_function=m)
        u.herramienta(ASSET, "save_assets", asset_paths=[MATERIAL_BASE.split(".")[0]])

    refs = {}
    for nombre, (color, rugosidad) in especificacion.items():
        ruta = f"{CARPETA_MATERIALES}/{nombre}"
        if u.herramienta(ASSET, "exists", path=ruta):
            mi = {"refPath": f"{ruta}.{nombre}"}
        else:
            mi = u.herramienta(MAT_INST, "create", folder_path=CARPETA_MATERIALES, asset_name=nombre,
                               parent={"refPath": MATERIAL_BASE})
        u.herramienta(MAT_INST, "set_vector_parameter", instance=mi, name="Color", value=hex_a_lineal(color))
        u.herramienta(MAT_INST, "set_scalar_parameter", instance=mi, name="Rugosidad", value=rugosidad)
        refs[nombre] = mi
    u.herramienta(ASSET, "save_assets", asset_paths=[f"{CARPETA_MATERIALES}/{n}" for n in especificacion])
    return refs


# --- geometría -----------------------------------------------------------------------------
def matriz(x, y, z, sx=1.0, sy=1.0, sz=1.0, yaw=0.0):
    """Matriz de instancia (formato de PerInstanceSMData): escala, giro en Z y traslación."""
    import math
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return {"transform": {
        "xPlane": {"x": c * sx, "y": s * sx, "z": 0, "w": 0},
        "yPlane": {"x": -s * sy, "y": c * sy, "z": 0, "w": 0},
        "zPlane": {"x": 0, "y": 0, "z": sz, "w": 0},
        "wPlane": {"x": x, "y": y, "z": z, "w": 1},
    }}


def rotacion_hacia(origen, destino):
    """(pitch, yaw, roll) para que una cámara en `origen` mire a `destino` (grados, convención de Unreal)."""
    import math
    dx, dy, dz = (b - a for a, b in zip(origen, destino))
    yaw = math.degrees(math.atan2(dy, dx))
    pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    return pitch, yaw, 0.0


def transform(x, y, z, yaw=0.0, escala=(1.0, 1.0, 1.0), pitch=0.0, roll=0.0):
    return {"location": {"x": x, "y": y, "z": z},
            "rotation": {"pitch": pitch, "yaw": yaw, "roll": roll},
            "scale": dict(zip("xyz", escala))}


SIN_COLISION = {"collisionProfileName": "NoCollision", "collisionEnabled": "NoCollision"}


def crear_ism(u, etiqueta, carpeta, malla, material, instancias, sombra=True, colision=False, propiedades=None):
    """Crea un actor con un InstancedStaticMeshComponent cargado con `instancias` (lista de matriz()). `propiedades`:
    más propiedades del componente (p. ej. invisible pero con sombra).

    PerInstanceSMData se escribe dos veces: la primera fija el tamaño del array (el componente reinicia
    las instancias nuevas a identidad) y la segunda escribe los valores. El dibujo se actualiza al
    guardar y recargar el nivel (Unreal.guardar_y_recargar).
    """
    actor = u.herramienta(SCENE, "add_to_scene_from_class", actor_type={"refPath": "/Script/Engine.Actor"},
                          name=etiqueta, xform=transform(0, 0, 0))
    u.herramienta(SCENE, "set_actor_folder", actor=actor, folder_path=carpeta)
    ism = u.herramienta(ACTOR, "add_component", owner=actor,
                        component_type={"refPath": "/Script/Engine.InstancedStaticMeshComponent"},
                        name="ISM_" + etiqueta)
    props = {"StaticMesh": {"refPath": malla}, "CastShadow": sombra}
    if material is not None:            # None: los materiales propios de la malla
        props["OverrideMaterials"] = [material]
    if not colision:
        props["BodyInstance"] = SIN_COLISION
    props.update(propiedades or {})
    u.herramienta(OBJECT, "set_properties", instance=ism, values=json.dumps(props))
    for _ in range(2):
        u.herramienta(OBJECT, "set_properties", instance=ism, values=json.dumps({"PerInstanceSMData": instancias}))
    leidas = json.loads(u.herramienta(OBJECT, "get_properties", instance=ism,
                                      properties=["PerInstanceSMData"]))["PerInstanceSMData"]
    if len(leidas) != len(instancias):
        raise ErrorUnreal(f"{etiqueta}: {len(leidas)} instancias en vez de {len(instancias)}")
    return actor, ism
