"""Capturas de aceptación de la fase 4: misma escena a distintas horas y con distintos climas.

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\capturas_clima.py docs/capturas/fase4 [--camara A]
     [--horas 07:00 12:00 17:00] [--climas despejado nublado lluvia_fuerte] [--fecha 2026-03-20] [--semilla 42]

Las horas se capturan con el clima "despejado"; los climas, a las 12:00 (o a la primera hora dada con --hora-climas).
Guarda una imagen por combinación, su plan en JSON y una hoja de comparación.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capturar_vistas import marcadores_visibles  # noqa: E402
from clima import SOL, aplicar_clima, plan_clima, postproceso  # noqa: E402
from entorno_parqueadero import CAMARA_ASPECTO  # noqa: E402
from sol import rotacion_luz  # noqa: E402
from unreal_mcp import ACTOR, OBJECT, Unreal  # noqa: E402


def pose_camara(u, letra):
    for r in u.actores_en_carpeta("Entorno/Vigilancia"):
        if u.herramienta(ACTOR, "get_label", actor=r) == f"CamaraVigilancia_{letra}":
            xf = u.herramienta(ACTOR, "get_actor_transform", actor=r)
            return (tuple(xf["location"][k] for k in "xyz"),
                    (xf["rotation"]["pitch"], xf["rotation"]["yaw"], xf["rotation"]["roll"]))
    raise RuntimeError(f"No está CamaraVigilancia_{letra}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prefijo")
    ap.add_argument("--camara", default="A")
    ap.add_argument("--horas", nargs="*", default=["07:00", "12:00", "17:00"])
    ap.add_argument("--climas", nargs="*", default=["despejado", "nublado", "lluvia_fuerte"])
    ap.add_argument("--hora-climas", default="12:00")
    ap.add_argument("--fecha", default="2026-03-20")
    ap.add_argument("--semilla", type=int, default=42)
    ap.add_argument("--espera", type=float, default=2.0, help="segundos para que se adapten exposición y nubes")
    args = ap.parse_args()
    prefijo = Path(args.prefijo)
    prefijo.parent.mkdir(parents=True, exist_ok=True)
    u = Unreal()
    pp = postproceso(u)
    ubic, rot = pose_camara(u, args.camara)
    combinaciones = [(h, "despejado") for h in args.horas] + [(args.hora_climas, c) for c in args.climas]
    marcadores_visibles(u, False)
    imagenes, planes = [], []
    try:
        for hora, clima in combinaciones:
            plan = plan_clima(args.semilla, hora=hora, clima=clima, fecha=args.fecha)
            aplicar_clima(u, plan, pp)
            time.sleep(args.espera)
            # Comprobación: la luz del editor apunta desde el sol calculado.
            rot_luz = json.loads(u.herramienta(OBJECT, "get_properties", instance={"refPath": SOL + ".LightComponent0"},
                                               properties=["RelativeRotation"]))["RelativeRotation"]
            esperado = rotacion_luz(plan["sol_elevacion"], plan["sol_azimut"])
            dif = max(abs(rot_luz["pitch"] - esperado[0]), abs((rot_luz["yaw"] - esperado[1] + 180) % 360 - 180))
            if dif > 0.1 and abs(esperado[0]) < 89.5:
                raise RuntimeError(f"La luz no coincide con el sol calculado: {rot_luz} vs {esperado}")
            ruta = prefijo.with_name(f"{prefijo.name}_{args.camara}_{hora.replace(':', '')}_{clima}.png")
            u.capturar(ruta, ubic, rot, aspecto=CAMARA_ASPECTO)
            img = cv2.resize(cv2.imread(str(ruta)), (640, 360))
            cv2.rectangle(img, (0, 0), (640, 26), (255, 255, 255), -1)
            cv2.putText(img, f"{hora} {clima} (sol {plan['sol_elevacion']:.0f} grados)", (6, 18),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
            imagenes.append(img)
            planes.append(plan)
            print(ruta.name, json.dumps({k: plan[k] for k in ("hora", "clima", "nubosidad", "niebla", "humedad_piso",
                                                               "sol_elevacion", "sol_azimut")}))
    finally:
        marcadores_visibles(u, True)
    while len(imagenes) % 3:
        imagenes.append(np.full_like(imagenes[0], 255))
    cv2.imwrite(str(prefijo.with_name(prefijo.name + f"_{args.camara}_hoja.png")),
                np.vstack([np.hstack(imagenes[i:i + 3]) for i in range(0, len(imagenes), 3)]))
    prefijo.with_name(prefijo.name + f"_{args.camara}_planes.json").write_text(json.dumps(planes, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
