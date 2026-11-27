"""Copia al asistente los datos que necesita del proyecto: la geometría de los 364 puestos y las tres lecturas del
lote real del 2026-11-09. Se corre una sola vez, en el equipo del proyecto; el portátil solo necesita la carpeta datos/.

    python exportar_datos.py
"""
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
from layout_parqueadero import build_layout  # noqa: E402

# lectura del sistema de puestos reales -> nombre con que la muestra el asistente
LECTURAS = {"clip1": "07:01", "clip2": "10:01", "clip3": "13:01"}


def main():
    layout = build_layout()
    lote_x, lote_y = layout["lote"]
    puestos = [{"id": p["id"], "zona": p["modulo"], "rect": [round(v / 100, 2) for v in p["rect"]]}
               for p in layout["puestos"]]
    datos = AQUI / "datos"
    (datos / "lecturas").mkdir(parents=True, exist_ok=True)
    (datos / "puestos.json").write_text(json.dumps({"lote": [lote_x / 100, lote_y / 100], "puestos": puestos},
                                                   ensure_ascii=False), encoding="utf-8")
    for clip, hora in LECTURAS.items():
        estado = json.loads((RAIZ / "runs" / "puestos" / "reales" / clip / "estado.json").read_text(encoding="utf-8"))
        estado["hora"] = hora
        (datos / "lecturas" / f"{hora.replace(':', '')}.json").write_text(json.dumps(estado, ensure_ascii=False),
                                                                          encoding="utf-8")
    print(f"{len(puestos)} puestos y {len(LECTURAS)} lecturas en {datos}")


if __name__ == "__main__":
    main()
