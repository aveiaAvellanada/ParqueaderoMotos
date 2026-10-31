"""Fase 4 (montaje): prepara el cielo, la luz y el postproceso para controlar hora y clima por escena.

Uso (editor abierto con /Game/Mapas/Parqueadero):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\generar_clima.py

- Oculta el domo pintado de la plantilla (SM_SkySphere): el cielo queda en manos de SkyAtmosphere y las nubes
  volumétricas, que sí cambian con el clima.
- Nubes: MI_Nubes (hija de m_SimpleVolumetricCloud_Inst) asignada a VolumetricCloud; clima.py ajusta su
  cobertura y densidad. La luz del sol proyecta sombras de nubes y toma el color de la atmósfera.
- Exposición: activa el rango extendido de luminancia del proyecto (EV100) y crea un PostProcessVolume global
  con exposición automática de histograma y adaptación casi instantánea (como una cámara de seguridad, pero
  reproducible).
- Ordena los actores de cielo y luz en la carpeta "Clima" del Outliner.
Es idempotente.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from unreal_mcp import ASSET, MAT_INST, NIVEL, OBJECT, PREFIJO_NIVEL, SCENE, ACTOR, Unreal, transform  # noqa: E402

CARPETA = "Clima"
CARPETA_ASSETS = "/Game/Clima"
NUBES_BASE = "/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst.m_SimpleVolumetricCloud_Inst"
CONFIG = "ConfigSettingsToolset.ConfigSettingsToolset"

ACTORES_CIELO = {   # nombre de objeto en el nivel -> (etiqueta, componente)
    "DirectionalLight_0": ("Sol", "LightComponent0"),
    "SkyLight_0": ("LuzCielo", "SkyLightComponent0"),
    "SkyAtmosphere_0": ("Atmosfera", "SkyAtmosphereComponent"),
    "VolumetricCloud_0": ("Nubes", "VolumetricCloudComponent"),
    "ExponentialHeightFog_0": ("Niebla", "HeightFogComponent0"),
    "StaticMeshActor_0": ("DomoPlantilla_Oculto", "StaticMeshComponent0"),
}
EXPOSICION = {   # EV100 (con el rango extendido): de penumbra al amanecer a mediodía despejado
    "bOverride_AutoExposureMethod": True, "autoExposureMethod": "AEM_Histogram",
    "bOverride_AutoExposureMinBrightness": True, "autoExposureMinBrightness": 6.0,
    "bOverride_AutoExposureMaxBrightness": True, "autoExposureMaxBrightness": 16.0,
    "bOverride_AutoExposureSpeedUp": True, "autoExposureSpeedUp": 20.0,
    "bOverride_AutoExposureSpeedDown": True, "autoExposureSpeedDown": 20.0,
    "bOverride_AutoExposureBias": True, "autoExposureBias": 0.0,
    "bOverride_AutoExposureApplyPhysicalCameraExposure": True, "autoExposureApplyPhysicalCameraExposure": False,
}


def ref(nombre):
    return {"refPath": PREFIJO_NIVEL + nombre}


def comp(nombre):
    return {"refPath": PREFIJO_NIVEL + nombre + "." + ACTORES_CIELO[nombre][1]}


def main():
    u = Unreal()
    if u.herramienta(SCENE, "get_current_level") != NIVEL:
        sys.exit(f"Abre {NIVEL} en el editor")

    # Rango extendido de exposición automática (valores en EV100).
    u.herramienta(CONFIG, "SetSectionProperties", containerName="Project", categoryName="Engine", sectionName="Rendering",
                  propertiesJson=json.dumps({"bExtendDefaultLuminanceRangeInAutoExposureSettings": True}))

    # Actores de cielo: etiqueta, carpeta y ajustes fijos.
    for nombre, (etiqueta, _) in ACTORES_CIELO.items():
        u.herramienta(ACTOR, "set_label", actor=ref(nombre), label=etiqueta)
        u.herramienta(SCENE, "set_actor_folder", actor=ref(nombre), folder_path=CARPETA)
    u.herramienta(OBJECT, "set_properties", instance=comp("StaticMeshActor_0"), values=json.dumps({"bVisible": False}))
    u.herramienta(OBJECT, "set_properties", instance=comp("DirectionalLight_0"), values=json.dumps(
        {"bCastCloudShadows": True, "bUseTemperature": False, "LightColor": {"r": 1, "g": 1, "b": 1, "a": 1},
         "bAtmosphereSunLight": True}))

    # Nubes controlables.
    u.herramienta(ASSET, "create_folder", path=CARPETA_ASSETS)
    ruta_mi = f"{CARPETA_ASSETS}/MI_Nubes"
    mi = ({"refPath": f"{ruta_mi}.MI_Nubes"} if u.herramienta(ASSET, "exists", path=ruta_mi) else
          u.herramienta(MAT_INST, "create", folder_path=CARPETA_ASSETS, asset_name="MI_Nubes",
                        parent={"refPath": NUBES_BASE}))
    u.herramienta(ASSET, "save_assets", asset_paths=[ruta_mi])
    u.herramienta(OBJECT, "set_properties", instance=comp("VolumetricCloud_0"), values=json.dumps({"Material": mi}))

    # Postproceso global.
    pp = next((r for r in u.actores_en_carpeta(CARPETA)
               if u.herramienta(ACTOR, "get_label", actor=r) == "Postproceso_Global"), None)
    if pp is None:
        pp = u.herramienta(SCENE, "add_to_scene_from_class", actor_type={"refPath": "/Script/Engine.PostProcessVolume"},
                           name="Postproceso_Global", xform=transform(1320, 2264, -50000))
        u.herramienta(SCENE, "set_actor_folder", actor=pp, folder_path=CARPETA)
    # Es global (bUnbound): se deja bajo tierra para que el editor no dibuje su caja en las capturas.
    u.herramienta(ACTOR, "set_actor_transform", actor=pp, xform=transform(1320, 2264, -50000))
    u.herramienta(OBJECT, "set_properties", instance=pp, values=json.dumps({"bUnbound": True, "Settings": EXPOSICION}))
    leido = json.loads(u.herramienta(OBJECT, "get_properties", instance=pp, properties=["bUnbound", "Settings"]))
    print("Postproceso global:", {k: leido["Settings"][k] for k in EXPOSICION if not k.startswith("bOverride")},
          "unbound:", leido["bUnbound"])

    if not u.herramienta(ASSET, "save_assets", asset_paths=[NIVEL]):
        raise RuntimeError("No se pudo guardar el nivel")
    print("Clima montado: domo oculto, MI_Nubes, sombras de nubes, exposicion EV100")


if __name__ == "__main__":
    main()
