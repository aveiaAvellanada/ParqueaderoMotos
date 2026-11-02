"""Comprobaciones de la demostración con Unreal (sección 7 del diseño). Cada una anota su resultado en
runs/demo/factibilidad.json.

Uso (editor abierto con /Game/Mapas/Parqueadero):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\verificar_demo.py tiempos --escenas 5 [--etiqueta remoto]
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\verificar_demo.py ventana
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\verificar_demo.py equivalencia --semillas 10 [--inmersivo]
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\verificar_demo.py seguidas --rondas 10

- tiempos: rondas con semillas desde la 1001: segundos por paso y pico de memoria de video.
- ventana: la misma vista con y sin una ventana encima del editor.
- equivalencia: escenas de validación por la ruta nueva, empezando desde una vista libre, comparadas con las imágenes
  del dataset de esas semillas.
- seguidas: rondas seguidas, sin intervenir a mano.
"""
import argparse
import datetime as dt
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
sys.path.insert(0, str(RAIZ / "pipeline"))
import anotacion as an  # noqa: E402
import demo_escena as ds  # noqa: E402
import demo_ronda as dr  # noqa: E402
import evaluar_puestos as ev  # noqa: E402
import visor  # noqa: E402
from capturar_dataset import (ESPERA_ESCENA, ajustar_fov, capturar, cargar_recursos, mover_visor,  # noqa: E402
                              preparar_visor, restaurar_visor)
from capturar_vistas import marcadores_visibles  # noqa: E402
from unreal_mcp import NIVEL, SCENE, Unreal  # noqa: E402

ARCHIVO = dr.CARPETA / "factibilidad.json"
ESPERA_VISTA_LIBRE = 2.0        # s en la vista libre antes de una captura: así llega una ronda de la demostración
SEMILLA_RONDAS = 1001
ESCENA_VENTANA = dict(hora="10:00", clima="despejado")      # sin lluvia, que cambia entre capturas


def anotar(clave, datos):
    """Agrega una medición a factibilidad.json, sin borrar las demás."""
    ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
    todo = json.loads(ARCHIVO.read_text(encoding="utf-8")) if ARCHIVO.exists() else {}
    todo[clave] = dict(datos, fecha=dt.datetime.now().isoformat(timespec="seconds"))
    ARCHIVO.write_text(json.dumps(todo, ensure_ascii=False, indent=1), encoding="utf-8")


class PicoVRAM(threading.Thread):
    """Mide la memoria de video usada cada 0,5 s y se queda con el pico."""

    def __init__(self):
        super().__init__(daemon=True)
        self.pico = 0
        self.detener = threading.Event()

    def run(self):
        while not self.detener.wait(0.5):
            salida = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                    capture_output=True, text=True, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
            if salida.returncode == 0:
                self.pico = max(self.pico, int(salida.stdout.split()[0]))


def abrir(inmersivo=dr.INMERSIVO):
    """Recursos y visor listos, como quedarán en la demostración."""
    u = Unreal(timeout=dr.TIMEOUT_UNREAL)
    if u.herramienta(SCENE, "get_current_level") != NIVEL:
        sys.exit(f"Abre {NIVEL} en el editor")
    r = cargar_recursos(u, dr.CAMARAS)
    marcadores_visibles(u, False)
    preparar_visor(u, r.pp_mascara, r.poses)
    if inmersivo:           # esconde la consola del editor, que preparar_visor necesita
        visor.inmersivo(u, True)
        ajustar_fov(u, r.poses)
    return r


def cerrar(r):
    """Deja el editor como estaba y sin cargar la GPU."""
    visor.inmersivo(r.u, False)
    visor.fijar_fov(r.u, dr.FOV_NORMAL)
    restaurar_visor(r.u)
    visor._poner_casilla(r.u, 2, "Visor en tiempo real", False)


def tamano_visor(r):
    img, fov = capturar(r.u, *r.poses["A"])
    return f"{img.shape[1]}x{img.shape[0]}", fov


def ronda(r, lector, semilla, armado=None):
    """Una ronda completa. Devuelve (armado, imágenes, lectura, segundos por paso)."""
    armado = armado or ds.armado_base(semilla, catalogo=r.catalogo)
    marcas = [("aplicar", time.perf_counter())]
    dr.aplicar_escena(r, armado)
    marcas.append(("camaras", time.perf_counter()))
    imagenes = dr.capturar_escena(r, armado)
    lectura = lector.leer(imagenes, lambda paso: marcas.append((paso, time.perf_counter())))
    marcas.append(("fin", time.perf_counter()))
    tiempos = {a[0]: b[1] - a[1] for a, b in zip(marcas, marcas[1:])}
    tiempos["espera"] = ESPERA_ESCENA
    tiempos["camaras"] -= ESPERA_ESCENA
    return armado, imagenes, lectura, tiempos


def medir_tiempos(args):
    r = abrir()
    pico = PicoVRAM()
    try:
        pico.start()
        detector = dr.detector_yolo()
        lector = dr.Lector(detector)
        filas = []
        for k in range(args.escenas):
            _, _, _, t = ronda(r, lector, SEMILLA_RONDAS + k)
            filas.append(t)
            print(f"Ronda {k + 1}: {sum(t.values()):.1f} s (" + ", ".join(f"{n} {v:.1f}" for n, v in t.items()) + ")", flush=True)
    finally:
        pico.detener.set()
        cerrar(r)
    medios = {n: round(float(np.mean([f[n] for f in filas])), 2) for n in filas[0]}
    total = round(float(np.mean([sum(f.values()) for f in filas])), 1)
    print(f"Medio por paso: {medios}\nTotal medio: {total} s\nPico de memoria de video: {pico.pico} MiB"
          + (f"\nAviso: {detector.aviso}" if detector.aviso else ""))
    anotar("tiempos" + (f"_{args.etiqueta}" if args.etiqueta else ""),
           dict(escenas=args.escenas, medios=medios, total_medio_s=total, pico_vram_mib=pico.pico, aviso=detector.aviso))


def medir_ventana(args):
    import tkinter as tk
    r = abrir()
    try:
        dr.aplicar_escena(r, ds.armado_base(SEMILLA_RONDAS, catalogo=r.catalogo, **ESCENA_VENTANA))
        mover_visor(r.u, *r.poses["A"])
        time.sleep(ESPERA_ESCENA)

        def foto():
            img, fov = capturar(r.u, *r.poses["A"])
            return an.recortar_captura(img, fov).astype(np.int16)

        primera, segunda = foto(), foto()
        panel = tk.Tk()
        panel.title("Panel de prueba")
        panel.configure(background="#20242a")
        panel.attributes("-topmost", True)
        panel.geometry(f"{round(panel.winfo_screenwidth() * 0.4)}x{panel.winfo_screenheight() - 80}"
                       f"+{round(panel.winfo_screenwidth() * 0.6)}+0")
        panel.update()
        time.sleep(1.0)
        panel.update()
        tercera = foto()
        panel.destroy()
    finally:
        cerrar(r)
    d0, d1 = float(np.abs(primera - segunda).mean()), float(np.abs(segunda - tercera).mean())
    print(f"d0 (sin ventana) = {d0:.3f}\nd1 (con ventana) = {d1:.3f}\n{'Pasa' if d1 <= d0 + 1.0 else 'NO pasa'}: d1 <= d0 + 1.0")
    anotar("ventana", dict(d0=round(d0, 3), d1=round(d1, 3), pasa=d1 <= d0 + 1.0))


def medir_equivalencia(args):
    r = abrir(args.inmersivo)
    try:
        tamano, fov = tamano_visor(r)
        lector_nuevo = dr.Lector(dr.detector_yolo())
        semillas = ev.escenas_de("val")[:args.semillas]
        with np.load(ev.SALIDAS / "detecciones_val.npz") as datos:
            guardadas = {s: [datos[f"e{s:05d}_{c}"] for c in dr.CAMARAS] for s in semillas}
        libre = dr.vista_general()
        filas = []
        for s in semillas:
            armado = ds.armado_base(s, catalogo=r.catalogo)
            dr.aplicar_escena(r, armado)
            mover_visor(r.u, *libre)
            time.sleep(ESPERA_VISTA_LIBRE)
            imagenes = dr.capturar_escena(r, armado)
            nueva = lector_nuevo.leer(imagenes)
            originales = {c: cv2.imread(str(ev.DATASET / "images" / "val" / f"e{s:05d}_{c}.jpg")) for c in dr.CAMARAS}
            dataset = dr.Lector(lambda ims, d=guardadas[s]: d).leer(originales)
            real = ev.ocupados_reales(armado["escena"], lector_nuevo.mapa)
            fila = dict(semilla=s, hora=armado["clima"]["hora"], clima=armado["clima"]["clima"],
                        acierto_nuevo=100 * float(((nueva["prob"] >= 0.5) == real).mean()),
                        acierto_dataset=100 * float(((dataset["prob"] >= 0.5) == real).mean()),
                        brillo_nuevo=float(np.mean(nueva["grises"])), brillo_dataset=float(np.mean(dataset["grises"])))
            filas.append(fila)
            print(f"Semilla {s} ({fila['hora']} {fila['clima']}): acierto {fila['acierto_nuevo']:.2f} % nueva, "
                  f"{fila['acierto_dataset']:.2f} % dataset; brillo {fila['brillo_nuevo']:.1f} y {fila['brillo_dataset']:.1f}", flush=True)
    finally:
        cerrar(r)
    nuevo, dataset = (float(np.mean([f[k] for f in filas])) for k in ("acierto_nuevo", "acierto_dataset"))
    diferencia = abs(nuevo - dataset)
    print(f"Visor {tamano}, FOV {fov}\nAcierto decidiendo en todos: {nuevo:.2f} % ruta nueva, {dataset:.2f} % dataset\n"
          f"Diferencia: {diferencia:.2f} puntos. {'Pasa' if diferencia <= 1.0 else 'NO pasa'}")
    clave = "equivalencia" + ("_inmersivo" if args.inmersivo else "") + (f"_{args.etiqueta}" if args.etiqueta else "")
    anotar(clave, dict(visor=tamano, fov=fov, acierto_nuevo=round(nuevo, 2), acierto_dataset=round(dataset, 2),
                       diferencia=round(diferencia, 2), pasa=diferencia <= 1.0, escenas=filas))


def medir_seguidas(args):
    r = abrir()
    terminadas, error = 0, None
    try:
        lector = dr.Lector(dr.detector_yolo())
        for k in range(args.rondas):
            try:
                _, _, _, t = ronda(r, lector, SEMILLA_RONDAS + k)
            except Exception as e:
                error = f"ronda {k + 1}: {type(e).__name__}: {str(e)[:300]}"
                break
            terminadas += 1
            print(f"Ronda {k + 1}: {sum(t.values()):.1f} s", flush=True)
    finally:
        cerrar(r)
    print(f"{terminadas} de {args.rondas} rondas" + (f"\nPrimer error: {error}" if error else ""))
    anotar("seguidas" + (f"_{args.etiqueta}" if args.etiqueta else ""), dict(rondas=args.rondas, terminadas=terminadas, error=error))
    if error:
        sys.exit(1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="comando", required=True)
    p = sub.add_parser("tiempos")
    p.add_argument("--escenas", type=int, default=5)
    p.add_argument("--etiqueta", help="sufijo de la medición en factibilidad.json")
    p.set_defaults(funcion=medir_tiempos)
    p = sub.add_parser("ventana")
    p.set_defaults(funcion=medir_ventana)
    p = sub.add_parser("equivalencia")
    p.add_argument("--semillas", type=int, default=10)
    p.add_argument("--inmersivo", action="store_true")
    p.add_argument("--etiqueta", help="sufijo de la medición en factibilidad.json")
    p.set_defaults(funcion=medir_equivalencia)
    p = sub.add_parser("seguidas")
    p.add_argument("--rondas", type=int, default=10)
    p.add_argument("--etiqueta", help="sufijo de la medición en factibilidad.json")
    p.set_defaults(funcion=medir_seguidas)
    args = ap.parse_args()
    args.funcion(args)


if __name__ == "__main__":
    main()
