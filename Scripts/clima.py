"""Hora y clima por escena (sección 7 de la especificación): plan determinista y su aplicación al nivel.

Florencia, Caquetá: clima tropical húmedo del piedemonte amazónico, muy lluvioso. Categorías y pesos de la
especificación (ajustables): despejado 25 %, parcialmente nublado 30 %, nublado 25 %, lluvia ligera 12 %,
lluvia fuerte 8 %; niebla matutina opcional. El sol sale de sol.py (NOAA) para la fecha y hora de la escena.

Uso como script (aplica y muestra el plan):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\clima.py --semilla 42 [--hora 12:00] [--clima nublado] [--fecha 2026-03-20]
"""
import argparse
import datetime as dt
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from entorno_parqueadero import POSTES, REFLECTOR_LUMENES  # noqa: E402
from sol import posicion, rotacion_luz  # noqa: E402
from unreal_mcp import ACTOR, MAT_INST, OBJECT, PREFIJO_NIVEL, Unreal  # noqa: E402

HORA_MIN, HORA_MAX = 6.25, 17.75   # 6:15–17:45: a las 6:00 y 18:00 el sol está en el horizonte (imagen casi negra)
# Noche (Camilo, 2026-11-01: "la universidad también es de noche"): de 18:45 hasta el fin de las clases. La luz sale de
# los reflectores de los postes; la luna (la misma luz direccional, tenue) oscurece el cielo y la niebla sin apagarlos
# del todo, porque la luz ambiente y la atmósfera dependen de esa luz. Hay un rango de exposición propio: los reflectores
# dan ~15 lux a 10 m, contra 100 000 del sol.
# Transición (amanecer y atardecer): las cámaras reales también graban esas horas, las más difíciles para un detector
# (poca luz, poco contraste, cielo mucho más claro que el piso, reflectores encendiéndose), así que pesan más de lo que
# les tocaría por su duración. El sol sigue siendo la luz direccional hasta SOL_CREPUSCULO; bajo el horizonte la
# atmósfera ya no deja pasar su luz directa y solo queda el resplandor del cielo.
PROB_NOCHE = 0.28
NOCHE_MIN, NOCHE_MAX = 18.75, 22.5
PROB_TRANSICION = 0.12
AMANECER = (5.5, 6.25)
ATARDECER = (17.75, 18.75)
SOL_CREPUSCULO = -10.0             # grados: por debajo ya es de noche y la luz direccional pasa a ser la luna
SOL_TRANSICION = 4.0               # grados: por debajo cuenta como transición para la cámara
LUNA_LUX = (0.02, 0.3)             # de luna nueva a luna llena
EV_DIA = (6.0, 16.0)               # rango de la exposición automática, en EV100
EV_TRANSICION = (-2.0, 14.0)
EV_NOCHE = (-3.0, 7.0)
SESGO_NOCHE = -0.7                 # EV de más: el piso bajo los reflectores no debe quemarse
ANIO = 2026
SOL_LUX = 100000                   # iluminancia del sol en lux (la atmósfera y las nubes la atenúan)

# Nubes (MI_Nubes): escala del patrón, cobertura, densidad y tormenta. El material simple de nubes no cierra
# el cielo por sí solo, así que los días cubiertos además vuelven blanquecina la atmósfera (Mie alto, Rayleigh
# bajo) y atenúan el sol directo (sol = factor de SOL_LUX). sesgo: compensación de exposición (EV).
# niebla: densidad de ExponentialHeightFog; lluvia: (mín, máx) de intensidad 0..1; humedad: piso mojado 0..1;
# contraste/saturación: postproceso.
CLIMAS = {
    "despejado": dict(peso=0.25, escala_nubes=256, cobertura=-0.30, densidad=0.008, tormenta=0.0, rayleigh=0.0331,
                      mie=0.004, sol=1.0, sesgo=-0.5, niebla=0.006, lluvia=(0, 0), humedad=0.0, contraste=1.0,
                      saturacion=1.0, cielo_azul=1.0),
    "parcialmente_nublado": dict(peso=0.30, escala_nubes=96, cobertura=0.30, densidad=0.03, tormenta=0.0,
                                 rayleigh=0.0331, mie=0.006, sol=1.0, sesgo=-0.5, niebla=0.010, lluvia=(0, 0),
                                 humedad=0.0, contraste=1.0, saturacion=1.0, cielo_azul=0.7),
    "nublado": dict(peso=0.25, escala_nubes=32, cobertura=2.0, densidad=0.2, tormenta=0.4, rayleigh=0.015, mie=0.04,
                    sol=0.15, sesgo=-0.8, niebla=0.020, lluvia=(0, 0), humedad=0.0, contraste=0.92, saturacion=0.9,
                    cielo_azul=0.15),
    "lluvia_ligera": dict(peso=0.12, escala_nubes=32, cobertura=4.0, densidad=0.3, tormenta=0.8, rayleigh=0.010,
                          mie=0.08, sol=0.06, sesgo=-0.8, niebla=0.035, lluvia=(0.2, 0.45), humedad=0.7,
                          contraste=0.88, saturacion=0.85, cielo_azul=0.0),
    "lluvia_fuerte": dict(peso=0.08, escala_nubes=32, cobertura=6.0, densidad=0.4, tormenta=1.0, rayleigh=0.006,
                          mie=0.14, sol=0.03, sesgo=-0.8, niebla=0.060, lluvia=(0.7, 1.0), humedad=1.0,
                          contraste=0.82, saturacion=0.78, cielo_azul=0.0),
}
# Curva de tono del postproceso (0 = sin la curva fílmica: lineal con la conversión a sRGB). La fílmica oscurecía las
# sombras y apretaba los claros (techo de la caseta, topes) mucho más que las cámaras reales; sin ella la relación
# entre zonas se parece a la del video (2026-11-11). El resto lo hace aspecto_camara.degradar.
CURVA_TONO = 0.0
# Efectos de lente que Unreal aplica por defecto y que las cámaras reales no tienen (2026-11-11): el bloom (0,675)
# levantaba los negros junto a lo claro (p5 del fondo de C: 20 contra 10 en el video), la viñeta (0,4) oscurecía las
# esquinas (aspecto_camara pone la suya, casi nula) y el destello de lente sale con el sol en cuadro.
OPTICA_UNREAL = dict(bloom=0.0, vineta=0.0, destello=0.0)
# Fondo real de las cámaras A y C (generar_fondo_real.py): la imagen de las 13:00, sin iluminación, por este brillo.
# El muro sale con el brillo exacto de su textura (no depende de la exposición), mientras que el piso queda a ~0,6 del
# de la textura con la exposición de Unreal de un día despejado: el brillo de día lo iguala (medido el 2026-11-11 a las
# 13:00: piso simulado / piso de la textura 0,58 en A y 0,62-0,74 en C). En la transición baja con el sol hasta la
# noche (casi negro). La compensación de exposición del clima lo mueve igual que al resto de la imagen.
FONDO_REAL_BRILLO = dict(dia=0.62, noche=0.04)
FONDO_REAL_SESGO = -0.5            # compensación de exposición con la que se midió el brillo de día (la de despejado)
# Luz del cielo (SkyLight_0): con el cielo despejado, la sombra del piso salía casi gris (B/R 1,24 en el render) y en
# el video de las 07:00 es azul (1,40 en la cámara 1, 2,33 en la 3, con el sol tibio): se tiñe de azul en proporción
# a cielo_azul del clima (nublado y lluvia, casi neutro). LightColor es un FColor (no pasa de 1): la intensidad
# compensa el tinte para que la luminancia no cambie (2026-11-11).
LUZ_CIELO = PREFIJO_NIVEL + "SkyLight_0.SkyLightComponent0"
LUZ_CIELO_AZUL = (0.75, 0.88, 1.0)
FONDOS_REALES = ("/Game/FondoReal/MI_FondoReal_A.MI_FondoReal_A", "/Game/FondoReal/MI_FondoReal_C.MI_FondoReal_C")
TASA_LLUVIA_MAX = 100000           # gotas por segundo con intensidad 1 (User.TasaLluvia de NS_Lluvia)
NIEBLA_MATUTINA = dict(probabilidad=0.3, hasta_hora=8.5, extra=0.05)
PISO_MOJADO_SIN_LLUVIA = dict(probabilidad=0.25, rango=(0.25, 0.6))   # llovió hace poco (nublado/parcial)
# Las líneas blancas del lote (MI_LineaBlanca) no estaban hasta el 2026-11-11: con lluvia quedaban secas y claras.
LINEAS_LOTE = ("MI_LineaBlanca", "MI_LineaAmarilla", "MI_LineaCrema", "MI_Flecha")
MATERIALES_HUMEDOS = ("MI_Concreto", "MI_Asfalto", *LINEAS_LOTE, "MI_PinturaBlanca", "MI_PinturaVial", "MI_Tope",
                      "MI_Terreno", "MI_HojaSeca")
MATERIALES_CHARCOS = ("MI_Concreto", "MI_Asfalto", *LINEAS_LOTE, "MI_PinturaBlanca", "MI_PinturaVial")
# Charcos (0..1, ~25 % del piso con 1): con lluvia crecen con la intensidad; con el piso mojado sin lluvia
# (llovió hace poco) quedan algunos pequeños.
CHARCOS_LLUVIA = (0.55, 1.0)       # intensidad 0 -> 0,55; intensidad 1 -> 1,0
CHARCOS_MOJADO = 0.7               # x humedad del piso cuando no llueve
# Reflectores de los postes (50 W): con fotocelda, encendidos solo con el sol bajo (amanecer, atardecer, noche).
REFLECTORES_SOL_MAX = 3.0          # grados de elevación del sol

SOL = PREFIJO_NIVEL + "DirectionalLight_0"
NIEBLA = PREFIJO_NIVEL + "ExponentialHeightFog_0.HeightFogComponent0"
ATMOSFERA = PREFIJO_NIVEL + "SkyAtmosphere_0.SkyAtmosphereComponent"
COMP_NUBES = PREFIJO_NIVEL + "VolumetricCloud_0.VolumetricCloudComponent"
NUBES = {"refPath": "/Game/Clima/MI_Nubes.MI_Nubes"}
NUBES_BASE = {"refPath": "/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst.m_SimpleVolumetricCloud_Inst"}


def plan_clima(semilla, hora=None, clima=None, fecha=None):
    """Plan determinista de hora y clima. Los argumentos opcionales fijan hora ("HH:MM"), clima y fecha."""
    rng = random.Random(f"clima-{semilla}")
    if fecha is None:
        fecha = dt.date(ANIO, 1, 1) + dt.timedelta(days=rng.randrange(365))
    elif isinstance(fecha, str):
        fecha = dt.date.fromisoformat(fecha)
    if hora is None:
        r = rng.random()
        if r < PROB_NOCHE:
            h = rng.uniform(NOCHE_MIN, NOCHE_MAX)
        elif r < PROB_NOCHE + PROB_TRANSICION:
            h = rng.uniform(*rng.choice((AMANECER, ATARDECER)))
        else:
            h = rng.uniform(HORA_MIN, HORA_MAX)
        hora = f"{int(h):02d}:{int(h % 1 * 60):02d}"
    nombres = list(CLIMAS)
    clima = clima or rng.choices(nombres, weights=[CLIMAS[c]["peso"] for c in nombres])[0]
    c = CLIMAS[clima]
    hh, mm = map(int, hora.split(":"))
    h_dec = hh + mm / 60
    cobertura = c["cobertura"] + rng.uniform(-0.08, 0.08)
    niebla = c["niebla"] * rng.uniform(0.8, 1.25)
    niebla_matutina = h_dec <= NIEBLA_MATUTINA["hasta_hora"] and rng.random() < NIEBLA_MATUTINA["probabilidad"]
    if niebla_matutina:
        niebla += NIEBLA_MATUTINA["extra"] * min(1.0, 1 - (h_dec - HORA_MIN) / (NIEBLA_MATUTINA["hasta_hora"] - HORA_MIN))
    lluvia = rng.uniform(*c["lluvia"]) if c["lluvia"][1] > 0 else 0.0
    humedad = c["humedad"] * (0.85 + 0.15 * lluvia) if lluvia else 0.0
    if not lluvia and clima != "despejado" and rng.random() < PISO_MOJADO_SIN_LLUVIA["probabilidad"]:
        humedad = rng.uniform(*PISO_MOJADO_SIN_LLUVIA["rango"])
    elev, az = posicion(dt.datetime.combine(fecha, dt.time(hh, mm)))
    noche = bool(elev < SOL_CREPUSCULO)
    franja = "noche" if noche else "transicion" if elev < SOL_TRANSICION else "dia"
    luz = dict(luz_elevacion=round(elev, 2), luz_azimut=round(az, 2), luz_lux=SOL_LUX * c["sol"])
    if noche:
        luz = dict(luz_elevacion=round(rng.uniform(25, 75), 2), luz_azimut=round(rng.uniform(0, 360), 2),
                   luz_lux=round(rng.uniform(*LUNA_LUX) * c["sol"], 4))
    ev_min, ev_max = dict(dia=EV_DIA, transicion=EV_TRANSICION, noche=EV_NOCHE)[franja]
    return dict(semilla=semilla, fecha=fecha.isoformat(), hora=hora, clima=clima, noche=noche, franja=franja, ev_min=ev_min,
                ev_max=ev_max, **luz,
                nubosidad=round(cobertura, 3), densidad_nubes=c["densidad"], escala_nubes=c["escala_nubes"],
                tormenta=c["tormenta"], rayleigh=c["rayleigh"], mie=c["mie"], sol_factor=c["sol"],
                sesgo_exposicion=c["sesgo"] + (SESGO_NOCHE if noche else 0.0), niebla=round(niebla, 4),
                niebla_matutina=niebla_matutina,
                intensidad_lluvia=round(lluvia, 3), humedad_piso=round(humedad, 3), contraste=c["contraste"],
                saturacion=c["saturacion"], sol_elevacion=round(elev, 2), sol_azimut=round(az, 2),
                reflectores=bool(elev < REFLECTORES_SOL_MAX),
                charcos=round(CHARCOS_LLUVIA[0] + (CHARCOS_LLUVIA[1] - CHARCOS_LLUVIA[0]) * lluvia if lluvia
                              else CHARCOS_MOJADO * humedad, 3))


def postproceso(u):
    for r in u.actores_en_carpeta("Clima"):
        if u.herramienta(ACTOR, "get_label", actor=r) == "Postproceso_Global":
            return r
    raise RuntimeError("Falta Postproceso_Global: ejecuta generar_clima.py")


def lluvia(u):
    """Componente de Niagara del actor "Lluvia" (generar_lluvia.py)."""
    for r in u.actores_en_carpeta("Clima"):
        if u.herramienta(ACTOR, "get_label", actor=r) == "Lluvia":
            return {"refPath": r["refPath"] + ".NiagaraComponent0"}
    raise RuntimeError("Falta el actor Lluvia: ejecuta generar_lluvia.py")


def reflectores(u):
    """Componentes de luz de los reflectores de los postes (generar_entorno.py)."""
    nombres = {p["reflector"] for p in POSTES}
    out = []
    for r in u.actores_en_carpeta("Entorno/Vigilancia"):
        if u.herramienta(ACTOR, "get_label", actor=r) in nombres:
            out.append(next(c for c in u.herramienta(ACTOR, "get_components", actor=r) if "LightComponent" in c["refPath"]))
    return out


def brillo_fondo_real(plan):
    """Brillo del fondo real: el de día con el sol sobre SOL_TRANSICION, el de noche bajo SOL_CREPUSCULO y en medio
    interpolado en escala logarítmica. Las nubes solo lo cambian por la compensación de exposición: la exposición
    automática deja el lote igual de claro y el fondo, sin iluminación, no depende de ella, así que la compensación
    (que oscurece todo lo demás) se le aplica aparte."""
    dia, noche = FONDO_REAL_BRILLO["dia"], FONDO_REAL_BRILLO["noche"]
    t = min(max((plan["sol_elevacion"] - SOL_CREPUSCULO) / (SOL_TRANSICION - SOL_CREPUSCULO), 0.0), 1.0)
    sesgo = 2.0 ** (plan["sesgo_exposicion"] - FONDO_REAL_SESGO)
    return round(float(noche * (dia / noche) ** t * sesgo), 4)


def luz_cielo(plan):
    """(color, intensidad) de la luz del cielo para el clima del plan."""
    f = CLIMAS[plan["clima"]].get("cielo_azul", 0.0)
    color = [1.0 + f * (c - 1.0) for c in LUZ_CIELO_AZUL]
    luminancia = 0.2126 * color[0] + 0.7152 * color[1] + 0.0722 * color[2]
    return {"r": round(color[0], 4), "g": round(color[1], 4), "b": round(color[2], 4), "a": 1.0}, round(1.0 / luminancia, 4)


def aplicar_clima(u, plan, pp=None, comp_lluvia=None, luces=None):
    """Aplica el plan al nivel: sol, nubes, atmósfera, niebla, postproceso, piso mojado y lluvia."""
    pp = pp or postproceso(u)
    comp_lluvia = comp_lluvia or lluvia(u)
    luces = reflectores(u) if luces is None else luces
    u.herramienta("NiagaraToolsets.NiagaraToolset_Component", "SetVariable", component=comp_lluvia, variable={
        "name": "TasaLluvia", "type": {"classStructOrEnum": {"refPath": "/Script/Niagara.NiagaraFloat"}},
        "value": {"struct": {"refPath": "/Script/Niagara.NiagaraFloat"},
                  "value": {"value": float(plan["intensidad_lluvia"] * TASA_LLUVIA_MAX)}}})
    pitch, yaw, roll = rotacion_luz(plan["luz_elevacion"], plan["luz_azimut"])
    v4 = lambda x: {"x": x, "y": x, "z": x, "w": 1.0}   # noqa: E731
    llamadas = [
        (f"{OBJECT}.set_properties", {"instance": {"refPath": SOL + ".LightComponent0"}, "values": json.dumps(
            {"RelativeRotation": {"pitch": pitch, "yaw": yaw, "roll": roll}, "Intensity": plan["luz_lux"]})}),
        (f"{OBJECT}.set_properties", {"instance": {"refPath": NIEBLA}, "values": json.dumps({"FogDensity": plan["niebla"]})}),
        (f"{OBJECT}.set_properties", {"instance": {"refPath": LUZ_CIELO}, "values": json.dumps(
            dict(zip(("LightColor", "Intensity"), luz_cielo(plan))))}),
        (f"{OBJECT}.set_properties", {"instance": {"refPath": ATMOSFERA}, "values": json.dumps(
            {"RayleighScatteringScale": plan["rayleigh"], "MieScatteringScale": plan["mie"]})}),
        (f"{OBJECT}.set_properties", {"instance": pp, "values": json.dumps({"Settings": {
            "bOverride_ToneCurveAmount": True, "toneCurveAmount": CURVA_TONO,
            "bOverride_BloomIntensity": True, "bloomIntensity": OPTICA_UNREAL["bloom"],
            "bOverride_VignetteIntensity": True, "vignetteIntensity": OPTICA_UNREAL["vineta"],
            "bOverride_LensFlareIntensity": True, "lensFlareIntensity": OPTICA_UNREAL["destello"],
            "bOverride_ColorContrast": True, "colorContrast": v4(plan["contraste"]),
            "bOverride_ColorSaturation": True, "colorSaturation": v4(plan["saturacion"]),
            "bOverride_AutoExposureMinBrightness": True, "autoExposureMinBrightness": plan["ev_min"],
            "bOverride_AutoExposureMaxBrightness": True, "autoExposureMaxBrightness": plan["ev_max"],
            "bOverride_AutoExposureBias": True, "autoExposureBias": plan["sesgo_exposicion"]}})}),
        (f"{MAT_INST}.set_scalar_parameter", {"instance": NUBES, "name": "Cloud_GlobalCoverage", "value": plan["nubosidad"]}),
        (f"{MAT_INST}.set_scalar_parameter", {"instance": NUBES, "name": "Cloud_GlobalDensity", "value": plan["densidad_nubes"]}),
        (f"{MAT_INST}.set_scalar_parameter", {"instance": NUBES, "name": "Layout_CloudGlobalScale", "value": plan["escala_nubes"]}),
        (f"{MAT_INST}.set_scalar_parameter", {"instance": NUBES, "name": "StormClouds", "value": plan["tormenta"]}),
        # Cambiar parámetros de MI_Nubes no refresca las nubes: se reasigna el material para forzarlo.
        (f"{OBJECT}.set_properties", {"instance": {"refPath": COMP_NUBES}, "values": json.dumps({"Material": NUBES_BASE})}),
        (f"{OBJECT}.set_properties", {"instance": {"refPath": COMP_NUBES}, "values": json.dumps({"Material": NUBES})}),
    ]
    for m in MATERIALES_HUMEDOS:
        llamadas.append((f"{MAT_INST}.set_scalar_parameter", {"instance": {"refPath": f"/Game/Materiales/{m}.{m}"},
                                                              "name": "Humedad", "value": plan["humedad_piso"]}))
    for m in MATERIALES_CHARCOS:
        llamadas.append((f"{MAT_INST}.set_scalar_parameter", {"instance": {"refPath": f"/Game/Materiales/{m}.{m}"},
                                                              "name": "Charcos", "value": plan.get("charcos", 0.0)}))
    for mi in FONDOS_REALES:
        llamadas.append((f"{MAT_INST}.set_scalar_parameter", {"instance": {"refPath": mi}, "name": "Brillo",
                                                              "value": brillo_fondo_real(plan)}))
    encendidos = plan.get("reflectores", plan["sol_elevacion"] < REFLECTORES_SOL_MAX)
    for c in luces:
        llamadas.append((f"{OBJECT}.set_properties", {"instance": c, "values": json.dumps(
            {"Intensity": REFLECTOR_LUMENES if encendidos else 0.0})}))
    u.lote(llamadas)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--semilla", type=int, required=True)
    ap.add_argument("--hora")
    ap.add_argument("--clima", choices=list(CLIMAS))
    ap.add_argument("--fecha")
    args = ap.parse_args()
    plan = plan_clima(args.semilla, args.hora, args.clima, args.fecha)
    aplicar_clima(Unreal(), plan)
    print(json.dumps(plan, ensure_ascii=False))


if __name__ == "__main__":
    main()
