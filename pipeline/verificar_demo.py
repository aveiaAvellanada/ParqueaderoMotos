"""Comprobaciones de la demostración con Unreal (sección 7 del diseño). Cada una anota su resultado en
runs/demo/factibilidad.json.

Uso (editor abierto con /Game/Mapas/Parqueadero):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\verificar_demo.py tiempos --escenas 5 [--etiqueta remoto]
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\verificar_demo.py ventana
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\verificar_demo.py equivalencia --semillas 10
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\verificar_demo.py seguidas --rondas 10
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\verificar_demo.py rondas --rondas 30
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\verificar_demo.py integridad
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\verificar_demo.py fijar

- tiempos: rondas con semillas desde la 1001: segundos por paso y pico de memoria de video.
- ventana: la misma vista con y sin una ventana encima del editor.
- equivalencia: escenas de validación por la sesión del panel, empezando desde una vista libre, comparadas con las
  imágenes del dataset de esas semillas.
- seguidas: rondas seguidas por la sesión del panel, sin intervenir a mano.
- rondas: como seguidas, con hora, clima, ocupación y colocación sorteados, desde la semilla 5001.
- integridad: los pesos y la evaluación de validación siguen iguales. No necesita el editor.
- fijar: toma los pesos y la evaluación de validación de ahora como la línea base de integridad (después de reentrenar y
  de volver a medir los puestos). No necesita el editor.
- equivalencia y los aciertos cuentan solo los puestos que ve alguna cámara (desde el 2026-11-11, A y C).
"""
import argparse
import datetime as dt
import hashlib
import json
import random
import subprocess
import sys
import threading
import time
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
sys.path.insert(0, str(RAIZ / "pipeline"))
import demo_escena as ds  # noqa: E402
import demo_ronda as dr  # noqa: E402
import evaluar_puestos as ev  # noqa: E402
import visor  # noqa: E402
from capturar_dataset import (ESPERA_ESCENA, ajustar_fov, cargar_recursos, mover_visor,  # noqa: E402
                              preparar_visor, restaurar_visor)
from capturar_vistas import marcadores_visibles  # noqa: E402
from clima import CLIMAS  # noqa: E402
from motos import modelos  # noqa: E402
from unreal_mcp import NIVEL, SCENE, Unreal  # noqa: E402

ARCHIVO = dr.CARPETA / "factibilidad.json"
CARPETA_COMPROBACION = dr.CARPETA / "comprobacion"
ESPERA_VISTA_LIBRE = 2.0        # s en la vista libre antes de una captura: así llega una ronda de la demostración
SEMILLA_RONDAS = 1001
SEMILLA_AZAR, SEMILLA_SORTEO, CADA_PASILLO = 2026, 5001, 6
OCUPACIONES = (0.05, 0.5, 0.9)
PASILLOS = (356, 992, 1628, 2264, 2900, 3536, 4172)     # cm: el centro de cada pasillo entre filas de puestos
SEMILLA_PASILLOS = 5101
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
    r.toma = preparar_visor(u, r.pp_mascara, r.poses, dr.CAMARAS)
    visor.porcentaje(u, dr.SUPERMUESTREO)    # como Sesion.conectar: capturar_escena ya no lo cambia por toma
    if inmersivo:           # esconde la consola del editor, que preparar_visor necesita
        visor.inmersivo(u, True)
        r.toma = ajustar_fov(u, r.poses, dr.CAMARAS)
    return r


def cerrar(r):
    """Deja el editor como estaba y sin cargar la GPU."""
    visor.inmersivo(r.u, False)
    visor.porcentaje(r.u, 100)
    visor.fijar_fov(r.u, dr.FOV_NORMAL)
    restaurar_visor(r.u)
    visor._poner_casilla(r.u, 2, "Visor en tiempo real", False)


def tamano_visor(r):
    t = r.toma
    return f"{t.ancho}x{t.alto}", {c: f for c, f in t.objetivo.items()}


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
        r.toma.mover("A", r.poses["A"])
        time.sleep(ESPERA_ESCENA)

        def foto():
            return r.toma.tomar("A", r.poses["A"])[1].astype(np.int16)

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


def sesion():
    """La sesión del panel, con sus rondas fuera del historial."""
    s = dr.Sesion(carpeta=CARPETA_COMPROBACION)
    s.conectar()
    return s


def medir_equivalencia(args):
    sesion_ = sesion()
    r, lector_nuevo = sesion_.r, sesion_.lector
    try:
        tamano, fov = tamano_visor(r)
        semillas = ev.escenas_de("val")[:args.semillas]
        datos = ev.detectar("val")         # las guardadas si son de los pesos de ahora
        guardadas = {s: [datos[f"e{s:05d}_{c}"] for c in dr.CAMARAS] for s in semillas}
        libre = dr.vista_general()
        filas = []
        for s in semillas:
            armado = ds.armado_base(s, catalogo=r.catalogo)     # semillas del dataset: un Pedido no las admite
            dr.aplicar_escena(r, armado)
            mover_visor(r.u, *libre)
            time.sleep(ESPERA_VISTA_LIBRE)
            imagenes = dr.capturar_escena(r, armado)
            nueva = lector_nuevo.leer(imagenes)
            originales = {c: cv2.imread(str(ev.DATASET / "images" / "val" / f"e{s:05d}_{c}.jpg")) for c in dr.CAMARAS}
            dataset = dr.Lector(lambda ims, d=guardadas[s]: d).leer(originales)
            real = ev.ocupados_reales(armado["escena"], lector_nuevo.mapa)
            v = nueva["visto"]
            fila = dict(semilla=s, hora=armado["clima"]["hora"], clima=armado["clima"]["clima"],
                        acierto_nuevo=100 * float(((nueva["prob"] >= 0.5) == real)[v].mean()),
                        acierto_dataset=100 * float(((dataset["prob"] >= 0.5) == real)[v].mean()),
                        brillo_nuevo=float(np.mean(nueva["grises"])), brillo_dataset=float(np.mean(dataset["grises"])))
            filas.append(fila)
            print(f"Semilla {s} ({fila['hora']} {fila['clima']}): acierto {fila['acierto_nuevo']:.2f} % nueva, "
                  f"{fila['acierto_dataset']:.2f} % dataset; brillo {fila['brillo_nuevo']:.1f} y {fila['brillo_dataset']:.1f}", flush=True)
    finally:
        sesion_.cerrar()
    nuevo, dataset = (float(np.mean([f[k] for f in filas])) for k in ("acierto_nuevo", "acierto_dataset"))
    diferencia = abs(nuevo - dataset)
    print(f"Visor {tamano}, FOV {fov}\nAcierto decidiendo en todos: {nuevo:.2f} % ruta nueva, {dataset:.2f} % dataset\n"
          f"Diferencia: {diferencia:.2f} puntos. {'Pasa' if diferencia <= 1.0 else 'NO pasa'}")
    anotar("equivalencia_final" + (f"_{args.etiqueta}" if args.etiqueta else ""),
           dict(visor=tamano, fov=fov, acierto_nuevo=round(nuevo, 2), acierto_dataset=round(dataset, 2),
                diferencia=round(diferencia, 2), pasa=diferencia <= 1.0, escenas=filas))


def correr_rondas(pedidos, etiqueta, clave):
    """Rondas seguidas por la sesión del panel, sin intervenir a mano. pedidos: lista de (pedido, puestos elegidos)."""
    s = sesion()
    filas, error = [], None
    try:
        for k, (pedido, elegidos) in enumerate(pedidos):
            try:
                resultado = s.preguntar(pedido, elegidos)
            except Exception as e:
                error = f"ronda {k + 1}: {type(e).__name__}: {str(e)[:300]}"
                break
            filas.append(dict(semilla=pedido.semilla, hora=resultado["clima"]["hora"], clima=resultado["clima"]["clima"],
                              ocupacion=pedido.ocupacion, cambios=pedido.cambios, segundos=round(sum(resultado["tiempos"].values()), 1),
                              respuestas=[(f["puesto"], f["estado"], f["verdad"], f["calificacion"]) for f in resultado["respuestas"]],
                              pasillo=[p["calificacion"] for p in resultado["pasillo"]], conteo=resultado["conteo"], avisos=resultado["avisos"]))
            print(f"Ronda {k + 1}: {filas[-1]['segundos']} s, {filas[-1]['hora']} {filas[-1]['clima']}, "
                  f"{filas[-1]['respuestas'] or filas[-1]['pasillo']}", flush=True)
    finally:
        s.cerrar()
    print(f"{len(filas)} de {len(pedidos)} rondas" + (f"\nPrimer error: {error}" if error else ""))
    anotar(clave + (f"_{etiqueta}" if etiqueta else ""), dict(rondas=len(pedidos), terminadas=len(filas), error=error, filas=filas))
    return filas, error


def medir_seguidas(args):
    pedidos = [(ds.Pedido(semilla=SEMILLA_RONDAS + k), ()) for k in range(args.rondas)]
    if correr_rondas(pedidos, args.etiqueta, "seguidas")[1]:
        sys.exit(1)


def pedido_sorteado(azar, semilla, pasillo, catalogo):
    """(pedido, puestos elegidos) de una ronda. pasillo: la y de la moto en un pasillo, o None para ponerla en un puesto.
    Sortea otra vez los casos que el plan rechaza."""
    while True:
        desde, hasta = (int(h[:2]) * 60 + int(h[3:]) for h in (ds.HORA_MIN, ds.HORA_MAX))
        minuto = azar.randrange(desde, hasta + 1)
        puesto = azar.randint(1, len(ds._layout()["puestos"]))
        cambio = (dict(tipo="pasillo", x=azar.randrange(300, 2300), y=pasillo) if pasillo else
                  dict(tipo="poner", puesto=puesto, colocacion=azar.choice(sorted(ds.COLOCACIONES)), lado=azar.choice((-1, 1))))
        pedido = ds.Pedido(semilla=semilla, ocupacion=azar.choice(OCUPACIONES), hora=f"{minuto // 60:02d}:{minuto % 60:02d}",
                           clima=azar.choice(sorted(CLIMAS)), cambios=[cambio])
        try:
            ds.armar_plan(pedido, catalogo)
        except ds.ErrorEscena:
            continue
        return pedido, () if pasillo else (puesto,)


def medir_rondas(args):
    azar = random.Random(SEMILLA_AZAR)
    catalogo = modelos()
    pedidos = [pedido_sorteado(azar, SEMILLA_SORTEO + k, PASILLOS[k // CADA_PASILLO % len(PASILLOS)] if k % CADA_PASILLO == CADA_PASILLO - 1 else None,
                               catalogo) for k in range(args.rondas)]
    filas, error = correr_rondas(pedidos, args.etiqueta, "rondas")
    por_caso = Counter((f["cambios"][0].get("colocacion", "pasillo"), c[3]) for f in filas for c in f["respuestas"])
    por_caso.update(("pasillo", c) for f in filas for c in f["pasillo"])
    print("Calificación por caso:", {f"{a}, {b}": n for (a, b), n in sorted(por_caso.items())})
    print(f"Medio por ronda: {np.mean([f['segundos'] for f in filas]):.1f} s")
    if error:
        sys.exit(1)


def medir_pasillos(args):
    """Una moto en cada pasillo, por turnos: motos_fuera no dice lo mismo en todo el lote."""
    azar = random.Random(SEMILLA_AZAR)
    catalogo = modelos()
    pedidos = [pedido_sorteado(azar, SEMILLA_PASILLOS + k, PASILLOS[k % len(PASILLOS)], catalogo) for k in range(args.rondas)]
    filas, error = correr_rondas(pedidos, args.etiqueta, "pasillos")
    por_pasillo = Counter((f["cambios"][0]["y"], c) for f in filas for c in f["pasillo"])
    print("Por pasillo:", {f"y={y}, {c}": n for (y, c), n in sorted(por_pasillo.items())})
    if error:
        sys.exit(1)


def sha256(ruta):
    return hashlib.sha256((RAIZ / ruta).read_bytes()).hexdigest()


def validacion_igual(linea, ahora):
    """Las dos evaluaciones dan lo mismo: lo que tarda una lectura cambia en cada corrida."""
    sin_tiempo = lambda e: {k: v for k, v in e.items() if k != "segundos_por_lectura"}
    return sin_tiempo(linea) == sin_tiempo(ahora)


def medir_integridad(args):
    huellas = json.loads((dr.CARPETA / "huellas.json").read_text(encoding="utf-8"))
    distintas = [ruta for ruta, huella in huellas.items() if sha256(ruta) != huella]
    linea, ahora = (json.loads(a.read_text(encoding="utf-8")) for a in (dr.CARPETA / "linea_base_val.json", RAIZ / "runs/puestos/evaluacion_val.json"))
    igual = validacion_igual(linea, ahora)
    print(f"Distintas: {distintas}\nValidación {'igual' if igual else 'distinta'}" if distintas or not igual else "Huellas iguales. Validación igual.")
    if distintas or not igual:
        sys.exit(1)


def fijar_integridad(args):
    rutas = ("pipeline/pesos_puestos.json", str(ev.PESOS.relative_to(RAIZ)).replace("\\", "/"))
    huellas = {ruta: sha256(ruta) for ruta in rutas}
    (dr.CARPETA / "huellas.json").write_text(json.dumps(huellas, ensure_ascii=False, indent=1), encoding="utf-8")
    (dr.CARPETA / "linea_base_val.json").write_text((RAIZ / "runs/puestos/evaluacion_val.json").read_text(encoding="utf-8"),
                                                     encoding="utf-8")
    print("Línea base de integridad:", huellas)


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
    p.add_argument("--etiqueta", help="sufijo de la medición en factibilidad.json")
    p.set_defaults(funcion=medir_equivalencia)
    p = sub.add_parser("seguidas")
    p.add_argument("--rondas", type=int, default=10)
    p.add_argument("--etiqueta", help="sufijo de la medición en factibilidad.json")
    p.set_defaults(funcion=medir_seguidas)
    p = sub.add_parser("rondas")
    p.add_argument("--rondas", type=int, default=30)
    p.add_argument("--etiqueta", help="sufijo de la medición en factibilidad.json")
    p.set_defaults(funcion=medir_rondas)
    p = sub.add_parser("pasillos")
    p.add_argument("--rondas", type=int, default=14)
    p.add_argument("--etiqueta", help="sufijo de la medición en factibilidad.json")
    p.set_defaults(funcion=medir_pasillos)
    p = sub.add_parser("integridad")
    p.set_defaults(funcion=medir_integridad)
    p = sub.add_parser("fijar")
    p.set_defaults(funcion=fijar_integridad)
    args = ap.parse_args()
    args.funcion(args)


if __name__ == "__main__":
    main()
