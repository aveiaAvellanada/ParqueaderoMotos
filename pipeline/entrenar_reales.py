"""Entrena el modelo de las cámaras reales con los cuadros etiquetados por pipeline/etiquetar_reales.py.

Uso:
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\entrenar_reales.py [--nombre reales_v1]
        [--prueba cam1_3,cam3_3] [--sinteticas 300] [--epocas 40] [--imgsz 1280] [--batch 3] [--todo]

- Parte del modelo final sintético (runs/motos/final/weights/best.pt), que ya conoce estos ángulos, la noche y
  la lluvia.
- Prueba: clips enteros que no se usan para entrenar (por defecto los de las 13:00 de las dos cámaras). Los
  cuadros de un mismo clip son casi iguales, así que separar por cuadro inflaría la nota.
- Validación (para elegir la mejor época): el último 25 % de cada clip de entrenamiento.
- Se mezclan --sinteticas imágenes del dataset sintético de noche, transición o lluvia: las grabaciones reales
  son todas de día y sin ellas el modelo olvidaría esas condiciones.
- Con --todo entrena con todos los clips (sin prueba): es el modelo que se usa de verdad, después de medir.

Ojo: las etiquetas de prueba también las pusieron los maestros. La nota mide cuánto se parece el alumno a los
maestros, no la verdad. Salida en runs/reales/<nombre>/ (pesos, gráficas y evaluacion.json).
"""
import argparse
import ctypes
import json
import os
import random
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
REALES = RAIZ / "dataset" / "reales_auto"
SINTETICO = RAIZ / "dataset" / "motos_yolo"
BASE = RAIZ / "runs" / "motos" / "final" / "weights" / "best.pt"
SALIDAS = RAIZ / "runs" / "reales"
MANTENER_DESPIERTO = 0x80000001
HILOS = 2


def copia_1280(cuadros):
    """Copia a 1280x720 para entrenar: a 2560x1440 los procesos que cargan imágenes llenan los 16 GB de RAM, y
    con imgsz 1280 YOLO las reduce a ese tamaño de todos modos. Las etiquetas YOLO son relativas: no cambian."""
    import cv2
    destino = REALES / "entreno_1280"
    for sub in ("images", "labels"):
        (destino / sub).mkdir(parents=True, exist_ok=True)
    for c in cuadros:
        img = destino / "images" / f"{c['nombre']}.jpg"
        etiqueta = REALES / "labels" / f"{c['nombre']}.txt"
        if not img.exists():
            original = cv2.imread(str(REALES / "images" / f"{c['nombre']}.jpg"))
            cv2.imwrite(str(img), cv2.resize(original, (1280, 720), interpolation=cv2.INTER_AREA),
                        [cv2.IMWRITE_JPEG_QUALITY, 95])
        (destino / "labels" / etiqueta.name).write_text(etiqueta.read_text(encoding="utf-8"), encoding="utf-8")
    for viejo in (destino / "labels").glob("*.cache"):
        viejo.unlink()
    return destino


def listas(prueba, n_sinteticas, todo):
    cuadros = json.loads((REALES / "cuadros.json").read_text(encoding="utf-8"))["cuadros"]
    destino = copia_1280(cuadros)
    por_clip = {}
    for c in cuadros:
        por_clip.setdefault(c["clip"], []).append(c)
    train, val, test = [], [], []
    for clip, cs in sorted(por_clip.items()):
        cs.sort(key=lambda c: c["cuadro"])
        rutas = [str(destino / "images" / f"{c['nombre']}.jpg") for c in cs]
        if clip in prueba and not todo:
            test += rutas
            continue
        corte = int(len(rutas) * 0.75)
        train += rutas[:corte]
        val += rutas[corte:]
    rng = random.Random(0)
    candidatas = []
    for ruta in sorted((SINTETICO / "images" / "train").glob("*.jpg")):
        clima = json.loads((SINTETICO / "meta" / f"{ruta.stem}.json").read_text(encoding="utf-8"))["clima"]
        if clima["franja"] != "dia" or "lluvia" in clima["clima"]:
            candidatas.append(str(ruta))
    sinteticas = rng.sample(candidatas, min(n_sinteticas, len(candidatas)))
    return train, val, test, sinteticas


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nombre", default="reales_v1")
    ap.add_argument("--prueba", default="cam1_3,cam3_3", help="clips que se dejan fuera para medir")
    ap.add_argument("--sinteticas", type=int, default=300)
    ap.add_argument("--epocas", type=int, default=40)
    ap.add_argument("--imgsz", type=int, default=1280)
    ap.add_argument("--batch", type=int, default=3)
    ap.add_argument("--base", type=Path, default=BASE)
    ap.add_argument("--todo", action="store_true", help="entrena con todos los clips, sin prueba")
    args = ap.parse_args()
    ctypes.windll.kernel32.SetThreadExecutionState(MANTENER_DESPIERTO)

    carpeta = SALIDAS / args.nombre
    carpeta.mkdir(parents=True, exist_ok=True)
    train, val, test, sinteticas = listas(set(args.prueba.split(",")), args.sinteticas, args.todo)
    for nombre, rutas in (("train", train + sinteticas), ("val", val), ("test", test)):
        (carpeta / f"{nombre}.txt").write_text("\n".join(rutas) + "\n", encoding="utf-8")
    data = carpeta / "data.yaml"
    lineas = [f"path: {carpeta.as_posix()}", "train: train.txt", "val: val.txt"]
    if test:
        lineas.append("test: test.txt")
    data.write_text("\n".join(lineas + ["names:", "  0: moto"]) + "\n", encoding="utf-8")
    resumen = {"reales_train": len(train), "reales_val": len(val), "reales_test": len(test),
               "sinteticas": len(sinteticas), "prueba": [] if args.todo else args.prueba.split(","),
               "base": str(args.base)}
    print(resumen, flush=True)

    from ultralytics import YOLO
    os.chdir(carpeta)
    modelo = YOLO(str(args.base))
    modelo.add_callback("on_fit_epoch_end", lambda t: print(
        f"Época {t.epoch + 1}/{t.epochs}: mAP50 {t.metrics.get('metrics/mAP50(B)', 0):.3f}, "
        f"mAP50-95 {t.metrics.get('metrics/mAP50-95(B)', 0):.3f}", flush=True) if t.epoch < t.epochs else None)
    modelo.train(data=str(data), epochs=args.epocas, imgsz=args.imgsz, batch=args.batch, workers=HILOS,
                 patience=12, seed=0, project=str(SALIDAS), name=args.nombre, exist_ok=True, plots=True)

    if test:
        evaluacion = {}
        for etiqueta, pesos in (("alumno", modelo.trainer.best), ("final_sintetico", BASE)):
            caja = YOLO(str(pesos)).val(data=str(data), split="test", imgsz=args.imgsz, batch=args.batch,
                                        workers=HILOS, plots=False, verbose=False, project=str(carpeta),
                                        name=f"prueba_{etiqueta}", exist_ok=True).box
            evaluacion[etiqueta] = {"mAP50": round(float(caja.map50), 3), "mAP50_95": round(float(caja.map), 3),
                                    "precision": round(float(caja.mp), 3), "recall": round(float(caja.mr), 3)}
            print(etiqueta, evaluacion[etiqueta], flush=True)
        resumen["evaluacion_prueba"] = evaluacion
    (carpeta / "evaluacion.json").write_text(json.dumps(resumen, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
