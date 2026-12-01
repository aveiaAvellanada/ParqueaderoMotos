"""Ajusta y mide la etapa de puestos con las escenas del dataset: cada una tiene las cámaras del mismo instante, y el
plan de la escena (motos.plan_escena) dice qué puestos están ocupados y dónde está cada moto.

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\evaluar_puestos.py --ajustar
     pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\evaluar_puestos.py [--conjunto test] [--hojas 6] [--camaras A C]

- --ajustar aprende los pesos del voto con las escenas de validación y los guarda en pipeline/pesos_puestos.json.
- Cada cámara arranca de su calibración fija y se alinea con las motos que ve; la pose real de la escena no se usa.
- Un puesto cuenta como ocupado si su moto está en él, bien o mal puesta. Las motos en pasillos o circulando van aparte.
- Desde el 2026-11-11 usa las cámaras A y C (pu.CAMARAS_LOTE). Los puestos que no ve ninguna quedan sin cámara: no
  entran al ajuste ni a los aciertos, y las cuentas reales de libres y motos son las de los puestos vistos.
- Salida en runs/puestos/: evaluacion_<conjunto>.json, detecciones_<conjunto>.npz (para no repetirlas; llevan la huella
  de los pesos de YOLO y se rehacen si los pesos cambian) y hojas/. Lo medido con 3 cámaras quedó en runs/puestos/v1_3camaras.
"""
import argparse
import csv
import json
import sys
import time
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
sys.path.insert(0, str(RAIZ / "pipeline"))
import puestos as pu  # noqa: E402
from motos import modelos  # noqa: E402
from personas import plan_completo  # noqa: E402

DATASET = RAIZ / "dataset" / "motos_yolo"
SALIDAS = RAIZ / "runs" / "puestos"
PESOS = RAIZ / "runs" / "motos" / "final" / "weights" / "best.pt"
IMGSZ = 1280
CONF_GUARDADA = 0.05            # las detecciones se guardan desde aquí; el umbral real se aplica después
MAX_DET = 500                   # una cámara llega a ver unas 270 motos
EN_PUESTO = ("puesto", "mal_puesta")
CERCA_FUERA = 300.0             # cm a los que debe quedar una moto fuera de puesto para contarla como acierto
GRUPOS_OCUPACION = (("casi_vacio", 0.0, 0.15), ("intermedio", 0.15, 0.85), ("casi_lleno", 0.85, 1.01))


def escenas_de(conjunto, dataset=DATASET):
    with open(Path(dataset) / "escenas.csv", encoding="utf-8") as f:
        return sorted({int(fila["escena"]) for fila in csv.DictReader(f) if fila["conjunto"] == conjunto})


def huella_pesos(pesos):
    """Ruta, tamaño y fecha de unos pesos de YOLO: las detecciones guardadas solo valen con los mismos pesos."""
    estado = Path(pesos).stat()
    return f"{Path(pesos).resolve()}|{estado.st_size}|{int(estado.st_mtime)}"


def detecciones_guardadas(cache, pesos=None):
    """Las detecciones de cache, o None si no existe o (con pesos) si se hicieron con otros pesos."""
    if not Path(cache).exists():
        return None
    with np.load(cache) as datos:
        if pesos is not None and ("_pesos" not in datos.files or str(datos["_pesos"]) != huella_pesos(pesos)):
            return None
        return {k: datos[k] for k in datos.files if k != "_pesos"}


def detectar(conjunto, pesos=PESOS):
    """{nombre de imagen: (N, 5) con x0, y0, x1, y1, confianza}."""
    cache = SALIDAS / f"detecciones_{conjunto}.npz"
    guardadas = detecciones_guardadas(cache, pesos)
    if guardadas is not None:
        return guardadas
    if cache.exists():
        print(f"{cache.name} se hizo con otros pesos de YOLO: se rehace", flush=True)
    from ultralytics import YOLO
    SALIDAS.mkdir(parents=True, exist_ok=True)
    carpeta = str(DATASET / "images" / conjunto)
    salida = {}
    for r in YOLO(str(pesos)).predict(carpeta, imgsz=IMGSZ, conf=CONF_GUARDADA, max_det=MAX_DET, batch=4, stream=True, verbose=False):
        cajas = r.boxes
        salida[Path(r.path).stem] = np.column_stack([cajas.xyxy.cpu().numpy(), cajas.conf.cpu().numpy()])
    np.savez_compressed(cache, _pesos=np.array(huella_pesos(pesos)), **salida)
    return salida


def recorrer(conjunto, vistas, pesos_yolo=PESOS):
    """Por cada escena: su plan, clima, imágenes, detecciones y rasgos, con las cámaras ya alineadas."""
    detecciones = detectar(conjunto, pesos_yolo)
    catalogo = modelos()
    for semilla in escenas_de(conjunto):
        plan, _ = plan_completo(semilla, catalogo=catalogo)
        imagenes, dets, lista = [], [], []
        clima = None
        inicio = time.perf_counter()
        for vista in vistas:
            nombre = f"e{semilla:05d}_{vista.nombre}"
            clima = json.loads((DATASET / "meta" / f"{nombre}.json").read_text(encoding="utf-8"))["clima"]
            imagen = cv2.imread(str(DATASET / "images" / conjunto / f"{nombre}.jpg"))
            det = detecciones[nombre]
            vista.alinear(det)
            lista.append(pu.rasgos(vista, det[det[:, 4] >= pu.CONF_MIN], cv2.cvtColor(imagen, cv2.COLOR_BGR2GRAY)))
            imagenes.append(imagen)
            dets.append(det)
        yield dict(semilla=semilla, plan=plan, clima=clima, imagenes=imagenes, detecciones=dets, rasgos=lista,
                   visto=pu.vistos(vistas), segundos=time.perf_counter() - inicio)


def ocupados_reales(plan, mapa):
    ids = {m["id"] for m in plan["motos"] if m["estado"] in EN_PUESTO}
    return np.array([p["id"] in ids for p in mapa])


def ajustar(vistas, mapa, pesos_yolo):
    """Aprende los pesos con los puestos que ve alguna cámara: los demás no tienen rasgos y solo moverían el sesgo."""
    x, y, vistos = [], [], []
    for e in recorrer("val", vistas, pesos_yolo):
        x.append(np.sum(e["rasgos"], axis=0))
        y.append(ocupados_reales(e["plan"], mapa))
        vistos.append(e["visto"])
    escenas = len(x)
    visto = np.concatenate(vistos)
    y_todas = np.concatenate(y).astype(np.float64)[visto]
    votos = pu.ajustar_pesos(np.vstack(x)[visto], y_todas)
    rasgos_contexto = np.vstack([pu.contexto(pu.logistica(xe, votos), mapa) for xe in x])[visto]
    contexto = pu.ajustar_pesos(rasgos_contexto, y_todas, regularizacion=1.0)
    salida = dict(escenas=escenas, camaras=[v.nombre for v in vistas], bordes=pu.BORDES, votos=[round(float(w), 5) for w in votos],
                  contexto=[round(float(w), 5) for w in contexto])
    pu.ARCHIVO_PESOS.write_text(json.dumps(salida, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Pesos ajustados con {escenas} escenas: {pu.ARCHIVO_PESOS}")


def hoja(e, vistas, mapa, estados, real, fuera, carpeta):
    """Las cámaras con los puestos coloreados y, al lado, el plano; los puestos mal leídos van con borde negro."""
    plano = pu.dibujar_mapa(mapa, estados, fuera)
    for p, estado, r in zip(mapa, estados, real):
        if (estado == pu.OCUPADO and not r) or (estado == pu.LIBRE and r):
            x0, y0, x1, y1 = (round(v * pu.ESCALA_MAPA) for v in p["rect"])
            cv2.rectangle(plano, (x0, y0), (x1, y1), (0, 0, 0), 3)
    camaras = np.vstack([cv2.resize(pu.dibujar_vista(v, i, estados), (960, 540)) for v, i in zip(vistas, e["imagenes"])])
    plano = cv2.resize(plano, (round(plano.shape[1] * camaras.shape[0] / plano.shape[0]), camaras.shape[0]))
    salida = np.hstack([camaras, plano])
    cuenta = Counter(str(s) for s in estados)
    texto = (f"Escena {e['semilla']} {e['clima']['hora']} {e['clima']['franja']}: libres {cuenta[pu.LIBRE]}, ocupados {cuenta[pu.OCUPADO]}, "
             f"sin confirmar {cuenta[pu.SIN_CONFIRMAR]}, sin camara {cuenta[pu.SIN_CAMARA]}. Libres reales vistos "
             f"{int((~real & (estados != pu.SIN_CAMARA)).sum())}")
    cv2.rectangle(salida, (0, 0), (960, 30), (0, 0, 0), -1)
    cv2.putText(salida, texto, (8, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
    carpeta.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(carpeta / f"e{e['semilla']:05d}.jpg"), salida, [cv2.IMWRITE_JPEG_QUALITY, 88])


def resumir(registros):
    s = Counter()
    for r in registros:
        s.update({k: v for k, v in r.items() if isinstance(v, int)})
    definidos_libres = s["libre_bien"] + s["libre_mal"]
    definidos_ocupados = s["ocupado_bien"] + s["ocupado_mal"]
    libres = np.array([r["libres_dichos"] + r["dudas"] / 2 - r["libres_reales"] for r in registros])
    motos = np.array([r["motos_dichas"] + r["dudas_ocupadas_prob"] - r["motos_reales"] for r in registros])
    return dict(escenas=len(registros), puestos_vistos=round(s["puestos"] / len(registros), 1),
                acierto_sin_dudar=round(100 * s["forzado_bien"] / s["puestos"], 2),
                sin_confirmar=round(100 * s["dudas"] / s["puestos"], 2),
                acierto_libre=round(100 * s["libre_bien"] / max(definidos_libres, 1), 2),
                acierto_ocupado=round(100 * s["ocupado_bien"] / max(definidos_ocupados, 1), 2),
                error_libres_medio=round(float(np.abs(libres).mean()), 1),
                error_libres_p90=round(float(np.percentile(np.abs(libres), 90)), 1),
                libres_reales_en_rango=round(100 * s["en_rango"] / len(registros), 1),
                error_motos_medio=round(float(np.abs(motos).mean()), 1),
                fuera_reales=s["fuera_reales"], fuera_dichas=s["fuera_dichas"], fuera_bien=s["fuera_bien"],
                fuera_sin_camara=s["fuera_sin_camara"])


def evaluar(conjunto, vistas, mapa, pesos_yolo, n_hojas):
    pesos = pu.cargar_pesos()
    registros, fallos, tiempos = [], np.zeros(len(mapa)), []
    orden = escenas_de(conjunto)
    con_hoja = set(orden[:: max(len(orden) // n_hojas, 1)][:n_hojas]) if n_hojas else set()
    for e in recorrer(conjunto, vistas, pesos_yolo):
        inicio = time.perf_counter()
        prob = pu.probabilidad(e["rasgos"], pesos, mapa)
        grises = [cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in e["imagenes"]]
        visto = e["visto"]
        estados = pu.clasificar(prob, pu.luz_puestos(vistas, grises), visto)
        fuera = pu.motos_fuera(vistas, e["detecciones"])
        tiempos.append(e["segundos"] + time.perf_counter() - inicio)
        real = ocupados_reales(e["plan"], mapa)
        libre, ocupado, duda = estados == pu.LIBRE, estados == pu.OCUPADO, estados == pu.SIN_CONFIRMAR
        sueltas = [(m["x"], m["y"]) for m in e["plan"]["motos"] if m["estado"] not in EN_PUESTO]
        # Como los puestos, solo cuentan las sueltas que alguna cámara puede ver (con A y C, parte del lote no se ve).
        vistas_sueltas = np.any([v.ve_en_piso(sueltas) for v in vistas], axis=0) if sueltas else np.zeros(0, bool)
        fuera_sin_camara = int((~vistas_sueltas).sum())
        sueltas = [s for s, ve in zip(sueltas, vistas_sueltas) if ve]
        fuera_reales = len(sueltas)
        fuera_bien = sum(any(np.hypot(x - a, y - b) <= CERCA_FUERA for a, b in sueltas) for x, y in fuera)
        fallos += (libre & real) | (ocupado & ~real)
        registros.append(dict(
            puestos=int(visto.sum()), forzado_bien=int(((prob >= 0.5) == real)[visto].sum()), dudas=int(duda.sum()),
            libre_bien=int((libre & ~real).sum()), libre_mal=int((libre & real).sum()),
            ocupado_bien=int((ocupado & real).sum()), ocupado_mal=int((ocupado & ~real).sum()),
            libres_dichos=int(libre.sum()), libres_reales=int((~real & visto).sum()), motos_reales=int((real & visto).sum()) + fuera_reales,
            motos_dichas=int(ocupado.sum()) + len(fuera), dudas_ocupadas_prob=float(prob[duda].sum()),
            en_rango=int(libre.sum() <= (~real & visto).sum() <= libre.sum() + duda.sum()), fuera_reales=fuera_reales,
            fuera_dichas=len(fuera), fuera_bien=fuera_bien, fuera_sin_camara=fuera_sin_camara, franja=e["clima"]["franja"],
            lluvia=e["clima"]["clima"].startswith("lluvia"),
            ocupacion=float(real.mean())))
        if e["semilla"] in con_hoja:
            hoja(e, vistas, mapa, estados, real, fuera, SALIDAS / "hojas")
    resultado = dict(todas=resumir(registros))
    for franja in ("dia", "transicion", "noche"):
        resultado[franja] = resumir([r for r in registros if r["franja"] == franja])
    resultado["lluvia"] = resumir([r for r in registros if r["lluvia"]])
    for nombre, minimo, maximo in GRUPOS_OCUPACION:
        grupo = [r for r in registros if minimo <= r["ocupacion"] < maximo]
        if grupo:
            resultado[nombre] = resumir(grupo)
    peores = np.argsort(-fallos)[:10]
    resultado["puestos_con_mas_fallos"] = {str(mapa[i]["id"]): int(fallos[i]) for i in peores}
    resultado["segundos_por_lectura"] = round(float(np.median(tiempos)), 3)
    (SALIDAS / f"evaluacion_{conjunto}.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    for nombre, r in resultado.items():
        if isinstance(r, dict) and "acierto_sin_dudar" in r:
            print(f"{nombre}: {r['escenas']} escenas, acierto {r['acierto_sin_dudar']} %, sin confirmar {r['sin_confirmar']} %, "
                  f"libre {r['acierto_libre']} %, ocupado {r['acierto_ocupado']} %, error en libres {r['error_libres_medio']} "
                  f"(p90 {r['error_libres_p90']}), real dentro del rango {r['libres_reales_en_rango']} %, error en motos {r['error_motos_medio']}, "
                  f"fuera de puesto: {r['fuera_dichas']} dichas, {r['fuera_bien']} bien, {r['fuera_reales']} reales vistas "
                  f"(más {r['fuera_sin_camara']} que no ve ninguna cámara)")
    print("Puestos con más fallos:", resultado["puestos_con_mas_fallos"])
    print(f"Lectura de una escena sin contar YOLO: {resultado['segundos_por_lectura']} s")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--conjunto", default="val", choices=("val", "test"))
    parser.add_argument("--pesos", type=Path, default=PESOS, help="pesos de YOLO")
    parser.add_argument("--ajustar", action="store_true", help="aprende los pesos del voto con validación")
    parser.add_argument("--hojas", type=int, default=0, help="escenas de las que guardar una hoja de control")
    parser.add_argument("--camaras", nargs="+", default=list(pu.CAMARAS_LOTE), help="cámaras que se juntan")
    args = parser.parse_args()
    mapa = pu.mapa_puestos()
    vistas = list(pu.vistas_fijas(mapa, args.camaras).values())
    if args.ajustar:
        ajustar(vistas, mapa, args.pesos)
    else:
        evaluar(args.conjunto, vistas, mapa, args.pesos, args.hojas)


if __name__ == "__main__":
    main()
