"""Hoja de revisión de los modelos de moto importados: primer plano de perfil de cada uno, con su YAW_MALLA.

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\revisar_modelos.py [salida.png] [carpeta ...]

Coloca cada modelo en una zona despejada lejos del lote, lo captura de perfil y lo borra. La cámara mira
hacia -Y, así que +X (donde los scripts esperan el frente) queda a la DERECHA: con YAW_MODELO bien puesto,
todas las motos deben mirar a la derecha.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from motos import MODELOS, RUTA_INFO_MODELOS, YAW_MODELO  # noqa: E402
from unreal_mcp import SCENE, Unreal, rotacion_hacia, transform  # noqa: E402

ZONA = (-50000, 0, 0)   # sobre el terreno, a 500 m del lote y fuera del bosque


def main():
    salida = Path(sys.argv[1] if len(sys.argv) > 1 else "docs/capturas/motos_orientacion.png")
    salida.parent.mkdir(parents=True, exist_ok=True)
    datos = json.loads(RUTA_INFO_MODELOS.read_text(encoding="utf-8"))
    elegidos = sys.argv[2:] or list(datos)
    u = Unreal()
    tmp = salida.with_name("_tmp_modelo.png")
    celdas = []
    for i, carpeta in enumerate(elegidos):
        info = datos[carpeta]
        x, y = ZONA[0] + i * 600, ZONA[1]
        a = u.herramienta(SCENE, "add_to_scene_from_asset", asset_path=info["malla"], name=f"Revision_{carpeta}",
                          xform=transform(x, y, ZONA[2], yaw=YAW_MODELO.get(carpeta, 0)))
        try:
            o = (x, y + 270, 75)
            u.capturar(tmp, o, rotacion_hacia(o, (x, y, 65)), ancho=1280)
        finally:
            u.herramienta(SCENE, "remove_from_scene", actor=a)
        img = cv2.imread(str(tmp))
        h, w = img.shape[:2]
        img = cv2.resize(img[int(h * 0.2):int(h * 0.85), int(w * 0.12):int(w * 0.88)], (560, 300))
        cv2.putText(img, f"{MODELOS[carpeta]['nombre']} (yaw {YAW_MODELO.get(carpeta, 0):.0f})", (8, 22),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
        cv2.putText(img, "frente ->", (440, 290), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 200), 2)
        celdas.append(img)
    tmp.unlink(missing_ok=True)
    if len(celdas) % 2:
        celdas.append(np.full_like(celdas[0], 255))
    cv2.imwrite(str(salida), np.vstack([np.hstack(celdas[i:i + 2]) for i in range(0, len(celdas), 2)]))
    print("Hoja:", salida)


if __name__ == "__main__":
    main()
