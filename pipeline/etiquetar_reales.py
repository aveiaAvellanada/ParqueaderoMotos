"""Etiquetado automático de las grabaciones reales con modelos ya entrenados ("maestros"), sin trabajo manual.

Uso:
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\etiquetar_reales.py grabacionesReales
        [--salida dataset/reales_auto] [--cada-s 1.5] [--maestros yolo26x,rtdetr,yoloe] [--solo-fusion]

Pasos:
1. Cuadros: lee cada video de corrido (saltar con seek falla en estos HEVC), descarta los cuadros grises que
   deja el decodificador y los 8 siguientes a cada uno, y toma uno cada --cada-s segundos.
2. Maestros: YOLO26x y RT-DETR-X (COCO, clase "motorcycle") y YOLOE-26x (texto "motorcycle", "scooter").
   Cada uno mira el cuadro completo y 9 pedazos de la mitad del tamaño (solapados al 50 %), para que las motos
   del fondo se vean grandes. Sus cajas quedan en cache (maestros/), así que --solo-fusion no vuelve a inferir.
   SAM 3 entra como cuarto maestro cuando exista runs/pesos/sam3.pt (pesos con acceso en Hugging Face).
3. Votación por cuadro: agrupa las cajas de los maestros que coinciden (IoU >= 0,55). Se acepta si la ven al
   menos 2 maestros, o 1 con confianza >= 0,6.
4. Votación en el tiempo (las cámaras están fijas y una moto parada no se mueve): sigue cada caja por los
   cuadros del mismo clip. Si una moto estable falta en un cuadro pero está antes y después, se rellena.
   Una caja dudosa que aparece en el mismo sitio en muchos cuadros se acepta.
5. Escribe images/ (resolución original), labels/ (YOLO, clase 0 "moto", igual que el sintético), meta/
   (todas las cajas y su decisión), revision/ (hojas para revisar de un vistazo) y resumen.json.
"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import torch
import torchvision

RAIZ = Path(__file__).resolve().parent.parent
PESOS = RAIZ / "runs" / "pesos"
MARGEN_GRIS = 8          # cuadros descartados después de cada cuadro gris (referencias rotas)
IOU_MAESTROS = 0.55
IOU_TIEMPO = 0.6
CONF_SOLO = 0.6          # un solo maestro basta con esta confianza
ALTO_MIN = 20            # px a resolución original
CONF_MIN = {"yolo26x": 0.15, "rtdetr": 0.35, "yoloe": 0.15, "sam3": 0.3}
COLORES = {3: (0, 220, 0), 2: (0, 200, 120), 1: (0, 200, 255), 0: (255, 160, 0)}  # votos -> color (BGR)


# ---------------------------------------------------------------- 1. cuadros
def es_gris(cuadro):
    p = cv2.resize(cuadro, (160, 90), interpolation=cv2.INTER_AREA).astype(np.int16)
    return (np.abs(p - 128) <= 6).all(axis=2).mean() > 0.25


def nombre_clip(video):
    m = re.match(r"cam(\d+)\s*\((\d+)\)", video.stem)
    return f"cam{m.group(1)}_{m.group(2)}" if m else re.sub(r"\W+", "_", video.stem)


def extraer_cuadros(video, cada_s, carpeta):
    """Dos lecturas de corrido: la primera marca los cuadros grises, la segunda guarda los elegidos."""
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 10.0
    malos = []
    while True:
        ok, c = cap.read()
        if not ok:
            break
        malos.append(es_gris(c))
    cap.release()
    n = len(malos)
    usable = np.ones(n, bool)
    for i in np.flatnonzero(malos):
        usable[i:i + MARGEN_GRIS + 1] = False
    paso = max(1, round(cada_s * fps))
    elegidos = []
    for objetivo in range(0, n, paso):
        cerca = [j for j in range(max(0, objetivo - paso // 3), min(n, objetivo + paso // 3 + 1)) if usable[j]]
        if cerca:
            elegidos.append(min(cerca, key=lambda j: abs(j - objetivo)))
    elegidos = sorted(set(elegidos))
    clip = nombre_clip(video)
    cap = cv2.VideoCapture(str(video))
    i, guardados, k = 0, [], 0
    while k < len(elegidos):
        ok, c = cap.read()
        if not ok:
            break
        if i == elegidos[k]:
            nombre = f"{clip}_f{i:05d}"
            cv2.imwrite(str(carpeta / f"{nombre}.jpg"), c, [cv2.IMWRITE_JPEG_QUALITY, 95])
            guardados.append({"nombre": nombre, "clip": clip, "cuadro": i, "t_s": round(i / fps, 2)})
            k += 1
        i += 1
    cap.release()
    return guardados, {"cuadros": n, "grises": int(sum(malos)), "usables": int(usable.sum()), "fps": fps,
                       "elegidos": len(guardados)}


# ---------------------------------------------------------------- 2. maestros
def pedazos(ancho, alto):
    """9 ventanas de la mitad del tamaño, solapadas al 50 %."""
    w, h = ancho // 2, alto // 2
    return [(x, y, x + w, y + h) for y in (0, h // 2, alto - h) for x in (0, w // 2, ancho - w)]


class Maestro:
    def __init__(self, nombre):
        from ultralytics import RTDETR, YOLO, YOLOE
        self.nombre = nombre
        self.imgsz = 1280
        if nombre == "yolo26x":
            self.modelo, self.clases = YOLO(str(PESOS / "yolo26x.pt")), [3]
        elif nombre == "rtdetr":
            # RT-DETR se entrenó a 640: a 1280 junta varias motos en una sola caja
            self.modelo, self.clases, self.imgsz = RTDETR(str(PESOS / "rtdetr-x.pt")), [3], 640
        elif nombre == "yoloe":
            self.modelo = YOLOE(str(PESOS / "yoloe-26x-seg.pt"))
            textos = ["motorcycle", "scooter"]
            antes = Path.cwd()
            os.chdir(PESOS)  # el modelo de texto (mobileclip2_b.ts) se busca y se descarga en la carpeta actual
            try:
                self.modelo.set_classes(textos, self.modelo.get_text_pe(textos))
            finally:
                os.chdir(antes)
            self.clases = None
        else:
            raise ValueError(nombre)

    def predecir(self, imagenes, imgsz):
        r = self.modelo.predict(imagenes, imgsz=imgsz, conf=CONF_MIN[self.nombre], classes=self.clases,
                                max_det=600, verbose=False)
        return [(x.boxes.xyxy.cpu().numpy(), x.boxes.conf.cpu().numpy()) for x in r]

    def detectar(self, cuadro):
        alto, ancho = cuadro.shape[:2]
        cajas, confs = [], []
        (b, c), = self.predecir([cuadro], self.imgsz)
        cajas.append(b), confs.append(c)
        ventanas = pedazos(ancho, alto)
        recortes = [cuadro[y0:y1, x0:x1] for x0, y0, x1, y1 in ventanas]
        for (x0, y0, x1, y1), (b, c) in zip(ventanas, self.predecir(recortes, self.imgsz)):
            if not len(b):
                continue
            # fuera las cajas cortadas por un borde interior del pedazo: esa moto sale entera en otro pedazo
            borde = 3
            ok = np.ones(len(b), bool)
            if x0 > 0:
                ok &= b[:, 0] > borde
            if y0 > 0:
                ok &= b[:, 1] > borde
            if x1 < ancho:
                ok &= b[:, 2] < (x1 - x0) - borde
            if y1 < alto:
                ok &= b[:, 3] < (y1 - y0) - borde
            b = b[ok] + np.array([x0, y0, x0, y0], np.float32)
            cajas.append(b), confs.append(c[ok])
        b, c = np.concatenate(cajas), np.concatenate(confs)
        if len(b):
            keep = torchvision.ops.nms(torch.from_numpy(b), torch.from_numpy(c), 0.5).numpy()
            b, c = b[keep], c[keep]
        alto_caja = b[:, 3] - b[:, 1] if len(b) else np.array([])
        sel = alto_caja >= ALTO_MIN
        return [[*map(lambda v: round(float(v), 1), bb), round(float(cc), 3)] for bb, cc in zip(b[sel], c[sel])]


# ---------------------------------------------------------------- 3. votación por cuadro
def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter + 1e-9)


def fusionar(por_maestro, n_maestros):
    todas = sorted(((m, c) for m, cs in por_maestro.items() for c in cs), key=lambda t: -t[1][4])
    grupos = []
    for maestro, c in todas:
        mejor, mejor_iou = None, IOU_MAESTROS
        for g in grupos:
            if maestro in g["maestros"]:
                continue
            v = iou(g["caja"], c)
            if v >= mejor_iou:
                mejor, mejor_iou = g, v
        if mejor is None:
            grupos.append({"maestros": {maestro: c}, "caja": c[:4]})
        else:
            mejor["maestros"][maestro] = c
            pesos = np.array([x[4] for x in mejor["maestros"].values()])
            cajas = np.array([x[:4] for x in mejor["maestros"].values()])
            mejor["caja"] = list((cajas * pesos[:, None]).sum(0) / pesos.sum())
    salida = []
    for g in grupos:
        confs = [x[4] for x in g["maestros"].values()]
        votos = len(g["maestros"])
        salida.append({"caja": [round(float(v), 1) for v in g["caja"]], "votos": votos,
                       "conf_max": round(max(confs), 3), "conf_media": round(sum(confs) / n_maestros, 3),
                       "maestros": sorted(g["maestros"]),
                       "acepta_cuadro": votos >= 2 or max(confs) >= CONF_SOLO})
    return salida


# ---------------------------------------------------------------- 4. votación en el tiempo
def votar_en_el_tiempo(cuadros):
    """cuadros: lista ordenada de dicts {"nombre", "grupos"} de un mismo clip. Añade "decision" a cada grupo y
    devuelve las cajas rellenadas por cuadro."""
    pistas = []  # {"caja": mediana, "cajas": [], "presente": {indice: grupo}}
    for k, c in enumerate(cuadros):
        for g in sorted(c["grupos"], key=lambda g: -g["conf_max"]):
            mejor, mejor_iou = None, IOU_TIEMPO
            for p in pistas:
                if k in p["presente"]:
                    continue
                v = iou(p["caja"], g["caja"])
                if v >= mejor_iou:
                    mejor, mejor_iou = p, v
            if mejor is None:
                mejor = {"cajas": [], "presente": {}}
                pistas.append(mejor)
            mejor["cajas"].append(g["caja"])
            mejor["presente"][k] = g
            mejor["caja"] = list(np.median(np.array(mejor["cajas"]), axis=0))
    n = len(cuadros)
    rellenos = {k: [] for k in range(n)}
    for p in pistas:
        idx = sorted(p["presente"])
        primero, ultimo = idx[0], idx[-1]
        tramo = ultimo - primero + 1
        presencia = len(idx) / tramo
        aceptados = sum(1 for g in p["presente"].values() if g["acepta_cuadro"])
        estable = tramo >= 3 and presencia >= 0.5 and aceptados >= max(2, 0.3 * len(idx))
        for k, g in p["presente"].items():
            if g["acepta_cuadro"]:
                g["decision"] = "aceptada"
            elif estable:
                g["decision"] = "aceptada_tiempo"
            else:
                g["decision"] = "dudosa"
        if estable and presencia >= 0.6:
            for k in range(primero + 1, ultimo):
                if k in p["presente"]:
                    continue
                antes = any(j in p["presente"] for j in range(k - 3, k))
                despues = any(j in p["presente"] for j in range(k + 1, k + 4))
                if antes and despues:
                    rellenos[k].append([round(float(v), 1) for v in p["caja"]])
    return rellenos


# ---------------------------------------------------------------- 5. salida
def escribir_yolo(ruta, cajas, ancho, alto):
    lineas = []
    for x1, y1, x2, y2 in cajas:
        x1, x2 = max(0.0, x1), min(float(ancho), x2)
        y1, y2 = max(0.0, y1), min(float(alto), y2)
        lineas.append(f"0 {(x1 + x2) / 2 / ancho:.6f} {(y1 + y2) / 2 / alto:.6f} {(x2 - x1) / ancho:.6f} "
                      f"{(y2 - y1) / alto:.6f}")
    ruta.write_text("\n".join(lineas) + ("\n" if lineas else ""), encoding="utf-8")


def dibujar(imagen, meta):
    d = imagen.copy()
    for g in meta["grupos"]:
        x1, y1, x2, y2 = map(int, g["caja"])
        if g["decision"] == "dudosa":
            cv2.rectangle(d, (x1, y1), (x2, y2), (0, 0, 255), 2)
            continue
        color = COLORES[min(g["votos"], 3)]
        cv2.rectangle(d, (x1, y1), (x2, y2), color, 4 if g["decision"] == "aceptada" else 3)
    for x1, y1, x2, y2 in meta["rellenos"]:
        cv2.rectangle(d, (int(x1), int(y1)), (int(x2), int(y2)), COLORES[0], 4)
    n = len(meta["cajas_finales"])
    cv2.rectangle(d, (0, d.shape[0] - 70), (d.shape[1], d.shape[0]), (0, 0, 0), -1)
    cv2.putText(d, f"{meta['nombre']}   motos etiquetadas: {n}   dudosas (rojo, sin etiqueta): "
                   f"{sum(g['decision'] == 'dudosa' for g in meta['grupos'])}",
                (20, d.shape[0] - 22), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (255, 255, 255), 3, cv2.LINE_AA)
    return d


def hojas_revision(salida, metas, por_hoja=4):
    carpeta = salida / "revision"
    carpeta.mkdir(exist_ok=True)
    for vieja in carpeta.glob("*.jpg"):
        vieja.unlink()
    for h in range(0, len(metas), por_hoja):
        grupo = metas[h:h + por_hoja]
        celdas = []
        for m in grupo:
            img = cv2.imread(str(salida / "images" / f"{m['nombre']}.jpg"))
            celdas.append(cv2.resize(dibujar(img, m), (1280, 720), interpolation=cv2.INTER_AREA))
        while len(celdas) < por_hoja:
            celdas.append(np.zeros_like(celdas[0]))
        filas = [np.hstack(celdas[i:i + 2]) for i in range(0, por_hoja, 2)]
        cv2.imwrite(str(carpeta / f"hoja_{h // por_hoja + 1:03d}.jpg"), np.vstack(filas), [cv2.IMWRITE_JPEG_QUALITY, 85])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("videos", type=Path, help="carpeta con los .mp4 (cam1 (1).mp4, cam3 (2).mp4, ...)")
    ap.add_argument("--salida", type=Path, default=RAIZ / "dataset" / "reales_auto")
    ap.add_argument("--cada-s", type=float, default=1.5, help="segundos entre cuadros elegidos")
    ap.add_argument("--maestros", default="yolo26x,rtdetr,yoloe")
    ap.add_argument("--solo-fusion", action="store_true", help="no extrae ni infiere: rehace la votación")
    args = ap.parse_args()

    salida = args.salida
    for sub in ("images", "labels", "meta", "maestros"):
        (salida / sub).mkdir(parents=True, exist_ok=True)
    nombres_maestros = args.maestros.split(",")
    if (PESOS / "sam3.pt").exists() and "sam3" not in nombres_maestros:
        print("Aviso: runs/pesos/sam3.pt existe, pero SAM 3 todavía no está conectado como maestro.")
    indice_ruta = salida / "cuadros.json"
    t0 = time.time()

    if not args.solo_fusion:
        indice, videos = [], {}
        for video in sorted(args.videos.glob("*.mp4")):
            guardados, info = extraer_cuadros(video, args.cada_s, salida / "images")
            indice += guardados
            videos[nombre_clip(video)] = {"archivo": video.name, **info}
            print(f"{video.name}: {info['elegidos']} cuadros ({info['grises']} grises de {info['cuadros']})", flush=True)
        indice_ruta.write_text(json.dumps({"videos": videos, "cuadros": indice}, indent=1), encoding="utf-8")
        print(f"Cuadros listos en {time.time() - t0:.0f} s", flush=True)
        for nombre in nombres_maestros:
            maestro = Maestro(nombre)
            t1 = time.time()
            for k, c in enumerate(indice):
                ruta = salida / "maestros" / f"{c['nombre']}.json"
                previo = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
                if nombre in previo:
                    continue
                img = cv2.imread(str(salida / "images" / f"{c['nombre']}.jpg"))
                previo[nombre] = maestro.detectar(img)
                ruta.write_text(json.dumps(previo), encoding="utf-8")
                if (k + 1) % 25 == 0:
                    print(f"  {nombre}: {k + 1}/{len(indice)} ({time.time() - t1:.0f} s)", flush=True)
            del maestro
            torch.cuda.empty_cache()
            print(f"{nombre} listo en {time.time() - t1:.0f} s", flush=True)

    datos = json.loads(indice_ruta.read_text(encoding="utf-8"))
    indice = datos["cuadros"]
    por_clip = {}
    for c in indice:
        por_clip.setdefault(c["clip"], []).append(c)
    metas, resumen = [], {"videos": datos["videos"], "maestros": nombres_maestros, "clips": {}}
    for clip, cuadros in por_clip.items():
        cuadros.sort(key=lambda c: c["cuadro"])
        for c in cuadros:
            maestros = json.loads((salida / "maestros" / f"{c['nombre']}.json").read_text(encoding="utf-8"))
            c["grupos"] = fusionar({m: maestros.get(m, []) for m in nombres_maestros}, len(nombres_maestros))
        rellenos = votar_en_el_tiempo(cuadros)
        cuenta = {"cuadros": len(cuadros), "aceptadas": 0, "aceptadas_tiempo": 0, "rellenadas": 0, "dudosas": 0}
        for k, c in enumerate(cuadros):
            finales = [g["caja"] for g in c["grupos"] if g["decision"] != "dudosa"] + rellenos[k]
            meta = {"nombre": c["nombre"], "clip": clip, "cuadro": c["cuadro"], "t_s": c["t_s"],
                    "grupos": c["grupos"], "rellenos": rellenos[k], "cajas_finales": finales}
            img = cv2.imread(str(salida / "images" / f"{c['nombre']}.jpg"), cv2.IMREAD_REDUCED_COLOR_2)
            alto, ancho = img.shape[0] * 2, img.shape[1] * 2
            escribir_yolo(salida / "labels" / f"{c['nombre']}.txt", finales, ancho, alto)
            (salida / "meta" / f"{c['nombre']}.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
            metas.append(meta)
            for g in c["grupos"]:
                cuenta[{"aceptada": "aceptadas", "aceptada_tiempo": "aceptadas_tiempo",
                        "dudosa": "dudosas"}[g["decision"]]] += 1
            cuenta["rellenadas"] += len(rellenos[k])
        cuenta["motos_por_cuadro"] = round((cuenta["aceptadas"] + cuenta["aceptadas_tiempo"] + cuenta["rellenadas"])
                                           / max(1, len(cuadros)), 1)
        resumen["clips"][clip] = cuenta
        print(clip, cuenta, flush=True)
    (salida / "resumen.json").write_text(json.dumps(resumen, indent=1), encoding="utf-8")
    (salida / "reales.yaml").write_text(
        f"# Cuadros reales etiquetados por pipeline/etiquetar_reales.py\npath: {salida.as_posix()}\n"
        f"train: images\nval: images\nnames:\n  0: moto\n", encoding="utf-8")
    hojas_revision(salida, metas)
    print(f"Listo en {time.time() - t0:.0f} s: {len(metas)} cuadros en {salida}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
