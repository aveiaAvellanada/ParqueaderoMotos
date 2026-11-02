"""Entrena el detector YOLO con dataset/motos_yolo y lo evalúa en el conjunto de prueba, por franja de luz.

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\entrenar.py [--nombre prueba] [--epocas 40] [--imgsz 960] [--batch 4]
     pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\entrenar.py --solo-evaluar runs\\motos\\prueba\\weights\\best.pt

Salida en runs/motos/<nombre>/: pesos, gráficas y evaluacion.json. Los pesos base quedan en runs/pesos/.
Con el editor de Unreal abierto quedan unos 4 GB de VRAM: apagar el tiempo real del visor y dejar batch 4.
Mantiene despierto el equipo mientras corre y anota la temperatura de la GPU en cada época.
"""
import argparse
import ctypes
import json
import os
import subprocess
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATASET = RAIZ / "dataset" / "motos_yolo"
SALIDAS = RAIZ / "runs" / "motos"
PESOS = RAIZ / "runs" / "pesos"
MANTENER_DESPIERTO = 0x80000001         # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
PACIENCIA = 12                          # épocas sin mejorar antes de parar
HILOS = 2                               # con 16 GB de RAM y el editor abierto, no más


def temperatura_gpu():
    salida = subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader"],
                            capture_output=True, text=True)
    return salida.stdout.strip()


def al_terminar_epoca(trainer):
    if trainer.epoch >= trainer.epochs:     # la validación final de Ultralytics dispara este mismo evento
        return
    m = trainer.metrics
    print(f"Época {trainer.epoch + 1}/{trainer.epochs}: mAP50 {m.get('metrics/mAP50(B)', 0):.3f}, "
          f"mAP50-95 {m.get('metrics/mAP50-95(B)', 0):.3f}, GPU {temperatura_gpu()} °C", flush=True)


def grupos():
    """Imágenes de prueba por franja de luz, cámara y lluvia: muestran qué condiciones le cuestan al modelo."""
    salida = defaultdict(list)
    for ruta in sorted((DATASET / "images" / "test").glob("*.jpg")):
        clima = json.loads((DATASET / "meta" / f"{ruta.stem}.json").read_text(encoding="utf-8"))["clima"]
        salida["todas"].append(ruta)
        salida[clima["franja"]].append(ruta)
        salida[f"camara_{ruta.stem[-1]}"].append(ruta)
        if "lluvia" in clima["clima"]:
            salida["lluvia"].append(ruta)
    return salida


def medir(modelo, nombre, rutas, carpeta, imgsz, batch):
    lista = carpeta / f"{nombre}.txt"
    lista.write_text("\n".join(str(r) for r in rutas), encoding="utf-8")
    data = carpeta / f"{nombre}.yaml"
    data.write_text(f"path: {DATASET.as_posix()}\ntrain: images/train\nval: images/val\n"
                    f"test: {lista.as_posix()}\nnames:\n  0: moto\n", encoding="utf-8")
    caja = modelo.val(data=str(data), split="test", imgsz=imgsz, batch=batch, workers=HILOS, plots=False,
                      verbose=False, project=str(carpeta), name=nombre, exist_ok=True).box
    return {"imagenes": len(rutas), "mAP50": round(float(caja.map50), 3), "mAP50_95": round(float(caja.map), 3),
            "precision": round(float(caja.mp), 3), "recall": round(float(caja.mr), 3)}


def evaluar(pesos, imgsz, batch):
    from ultralytics import YOLO
    pesos = Path(pesos)
    carpeta = pesos.parent.parent / "evaluacion"
    carpeta.mkdir(exist_ok=True)
    modelo = YOLO(str(pesos))
    resultado = {nombre: medir(modelo, nombre, rutas, carpeta, imgsz, batch) for nombre, rutas in grupos().items()}
    (carpeta.parent / "evaluacion.json").write_text(json.dumps(resultado, indent=2, ensure_ascii=False), encoding="utf-8")
    for nombre, r in resultado.items():
        print(f"{nombre}: {r['imagenes']} imágenes, mAP50 {r['mAP50']}, mAP50-95 {r['mAP50_95']}, "
              f"precisión {r['precision']}, recall {r['recall']}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nombre", default="prueba")
    ap.add_argument("--modelo", default="yolo26s.pt")
    ap.add_argument("--epocas", type=int, default=40)
    ap.add_argument("--imgsz", type=int, default=960)
    ap.add_argument("--batch", type=int, default=4)
    ap.add_argument("--solo-evaluar", help="ruta a unos pesos ya entrenados")
    ap.add_argument("--sobrescribir", action="store_true", help="reutiliza runs/motos/<nombre> si ya existe")
    args = ap.parse_args()
    ctypes.windll.kernel32.SetThreadExecutionState(MANTENER_DESPIERTO)
    if args.solo_evaluar:
        evaluar(Path(args.solo_evaluar).resolve(), args.imgsz, args.batch)
        return
    from ultralytics import YOLO
    PESOS.mkdir(parents=True, exist_ok=True)
    os.chdir(PESOS)                     # Ultralytics baja los pesos base a la carpeta actual
    modelo = YOLO(args.modelo)
    modelo.add_callback("on_fit_epoch_end", al_terminar_epoca)
    modelo.train(data=str(DATASET / "data.yaml"), epochs=args.epocas, imgsz=args.imgsz, batch=args.batch,
                 workers=HILOS, patience=PACIENCIA, seed=0, project=str(SALIDAS), name=args.nombre,
                 exist_ok=args.sobrescribir)
    evaluar(modelo.trainer.best, args.imgsz, args.batch)


if __name__ == "__main__":
    main()
