"""Fase 6: arma el dataset final para YOLO a partir de lo que capturó capturar_dataset.py.

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\armar_dataset.py dataset\\crudo dataset\\motos_yolo
         [--proporcion 0.7 0.2 0.1] [--semilla 2026]

- Separación entrenamiento / validación / prueba (70/20/10) por escena, no por imagen: las 3 imágenes de una escena
  (cámaras A, B y C de la misma semilla) van siempre al mismo conjunto, así no hay fugas entre conjuntos. El sorteo
  es determinista y está estratificado por clima (cada conjunto tiene la misma mezcla de climas).
- Estructura de Ultralytics: <salida>/images/{train,val,test}/*.jpg, <salida>/labels/{train,val,test}/*.txt y
  <salida>/meta/*.json; data.yaml con rutas relativas (path = la carpeta del dataset) y la clase 0 = moto.
- README.md con el origen, el tamaño, la separación, las estadísticas (motos por imagen, tamaños de caja, climas,
  horas, ocupación) y las licencias de los modelos que salen en las imágenes.
- escenas.csv: una fila por imagen (conjunto, escena, cámara, hora, clima, lluvia, ocupación, motos).
Solo copia las escenas completas (las 3 cámaras con imagen, etiqueta y metadatos). Es idempotente: rehace <salida>.
"""
import argparse
import csv
import json
import random
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

CONJUNTOS = ("train", "val", "test")
RAIZ = Path(__file__).resolve().parent.parent


def escenas_completas(crudo):
    por_semilla = defaultdict(list)
    for meta in sorted((crudo / "meta").glob("*.json")):
        nombre = meta.stem
        if (crudo / "images" / f"{nombre}.jpg").exists() and (crudo / "labels" / f"{nombre}.txt").exists():
            por_semilla[int(nombre[1:6])].append(nombre)
    return {s: n for s, n in por_semilla.items() if len(n) == 3}


def separar(escenas, metas, proporcion, semilla):
    """{semilla_escena: conjunto}, estratificado por clima."""
    rng = random.Random(semilla)
    por_clima = defaultdict(list)
    for s in sorted(escenas):
        por_clima[metas[escenas[s][0]]["clima"]["clima"]].append(s)
    asignacion = {}
    for clima, lista in sorted(por_clima.items()):
        rng.shuffle(lista)
        n = len(lista)
        n_train = round(n * proporcion[0])
        n_val = round(n * proporcion[1])
        for i, s in enumerate(lista):
            asignacion[s] = "train" if i < n_train else "val" if i < n_train + n_val else "test"
    return asignacion


def estadisticas(filas, metas):
    motos = np.array([f["motos"] for f in filas])
    cajas = [a["caja"] for m in metas.values() for a in m["anotadas"]]
    w = np.array([c[2] - c[0] for c in cajas])
    h = np.array([c[3] - c[1] for c in cajas])
    return dict(imagenes=len(filas), motos=int(motos.sum()), motos_min=int(motos.min()), motos_mediana=int(np.median(motos)),
                motos_max=int(motos.max()), caja_ancho=(int(w.min()), int(np.median(w)), int(w.max())),
                caja_alto=(int(h.min()), int(np.median(h)), int(h.max())),
                descartadas=sum(len(m["descartadas"]) for m in metas.values()))


def tabla(contador, total):
    return "\n".join(f"| {k} | {v} | {v / total:.0%} |" for k, v in sorted(contador.items()))


def creditos():
    """Tablas de modelos de docs/CREDITOS.md (motos, árboles, vegetación) para el README."""
    texto = (RAIZ / "docs" / "CREDITOS.md").read_text(encoding="utf-8")
    partes = []
    for titulo in ("## Modelos de moto", "## Modelos de árbol", "## Vegetación y piso de la franja alrededor del lote"):
        if titulo in texto:
            seccion = texto[texto.index(titulo):].split("\n## ", 2)[0]
            partes.append("#" + "\n".join(l for l in seccion.splitlines() if l.startswith(("#", "|"))))
    return "\n\n".join(partes)


def readme(salida, est_total, est, filas, metas, proporcion, semilla):
    climas = Counter(f["clima"] for f in filas)
    horas = Counter(f"{int(f['hora'][:2]):02d}:00-{int(f['hora'][:2]) + 1:02d}:00" for f in filas)
    ocup = Counter(("0-15 %" if f["ocupacion"] < 0.15 else "15-50 %" if f["ocupacion"] < 0.5 else "50-85 %"
                    if f["ocupacion"] < 0.85 else "85-100 %") for f in filas)
    n_escenas = len({f["escena"] for f in filas})
    filas_conj = "\n".join(f"| {c} | {est[c]['imagenes'] // 3} | {est[c]['imagenes']} | {est[c]['motos']} |" for c in CONJUNTOS)
    t = est_total
    texto = f"""# Dataset sintético: motos en el parqueadero (YOLO)

Imágenes sintéticas de las 3 cámaras de vigilancia del parqueadero de motos de la universidad en Florencia, Caquetá,
generadas en Unreal Engine 5.8 (proyecto ParqueaderoMotos, `docs/ESPECIFICACION_PARQUEADERO_UNREAL.md`), con
etiquetas automáticas. Una sola clase: `0 = moto`.

## Contenido

- {t['imagenes']} imágenes JPEG de 1280 × 720 ({n_escenas} escenas × 3 cámaras), {t['motos']} motos anotadas.
- `images/<conjunto>/*.jpg`, `labels/<conjunto>/*.txt` (YOLO: `clase cx cy w h`, normalizado),
  `meta/*.json` (cámara, pose, hora, fecha, clima, lluvia, charcos, ocupación, semilla, variaciones y cada moto
  anotada o descartada con su caja en píxeles y su fracción visible), `escenas.csv` (una fila por imagen) y
  `data.yaml` (listo para Ultralytics).
- Nombre: `e<semilla>_<cámara>`; la semilla reproduce la escena completa (motos, hora, clima y variaciones).

## Separación

Por escena, no por imagen (las 3 cámaras de una escena van al mismo conjunto), {proporcion[0]:.0%} / {proporcion[1]:.0%} /
{proporcion[2]:.0%}, estratificada por clima, semilla {semilla}.

| Conjunto | Escenas | Imágenes | Motos |
|---|---|---|---|
{filas_conj}

## Cómo se hicieron las etiquetas

- Caja: los vértices reales del modelo 3D de cada moto proyectados con la pose exacta de la cámara (incluida su
  variación de ±1°), recortada al borde de la imagen. Cubre la moto entera aunque una parte esté tapada.
- Se anota una moto si se ve al menos el 30 % de ella (medido con una máscara por stencil: cuenta lo que tapan
  otras motos, los árboles, la caseta y el borde de la imagen) y su caja mide al menos 12 × 12 px.
  {t['descartadas']} motos quedaron sin anotar por verse menos; están en `meta/*.json` con el motivo.
- Motos por imagen: mínimo {t['motos_min']}, mediana {t['motos_mediana']}, máximo {t['motos_max']}.
  Cajas (px): ancho {t['caja_ancho'][0]} / {t['caja_ancho'][1]} / {t['caja_ancho'][2]} y alto {t['caja_alto'][0]} /
  {t['caja_alto'][1]} / {t['caja_alto'][2]} (mínimo / mediana / máximo).

## Variación

- 11 modelos de moto reales (calle, trail, doble propósito, scooter, deportiva), ocupación del 0 al 100 %, ±5 cm y
  ±5° por moto y 10-15 % estacionadas al revés.
- Hora de 6:15 a 17:45 con el sol calculado para Florencia en un día al azar del año; climas con los pesos de la
  especificación; niebla matutina; piso mojado y charcos con la lluvia.
- Por imagen: pose de la cámara ±1°, exposición ±0,3 EV, desenfoque leve, ruido de sensor y JPEG de calidad 60-92.

| Clima | Imágenes | % |
|---|---|---|
{tabla(climas, len(filas))}

| Hora | Imágenes | % |
|---|---|---|
{tabla(horas, len(filas))}

| Ocupación | Imágenes | % |
|---|---|---|
{tabla(ocup, len(filas))}

## Entrenar

```
yolo detect train data={salida.as_posix()}/data.yaml model=yolo11n.pt imgsz=1280 batch=4 project=runs
```
(RTX 4060 de 8 GB: batch pequeño y el editor de Unreal cerrado).

## Licencias

Las imágenes muestran modelos de terceros. Los CC-BY 4.0 exigen citar al autor donde se compartan las imágenes;
los de licencia estándar de Sketchfab se pueden usar en imágenes renderizadas pero los modelos no se redistribuyen.
Texturas del piso: Poly Haven y ambientCG (CC0) y fotos propias. Detalle en `docs/CREDITOS.md`.

{creditos()}
"""
    (salida / "README.md").write_text(texto, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("crudo")
    ap.add_argument("salida")
    ap.add_argument("--proporcion", type=float, nargs=3, default=[0.7, 0.2, 0.1])
    ap.add_argument("--semilla", type=int, default=2026)
    args = ap.parse_args()
    crudo, salida = Path(args.crudo), Path(args.salida)
    escenas = escenas_completas(crudo)
    if not escenas:
        sys.exit(f"No hay escenas completas en {crudo}")
    metas = {n: json.loads((crudo / "meta" / f"{n}.json").read_text(encoding="utf-8")) for ns in escenas.values() for n in ns}
    asignacion = separar(escenas, metas, args.proporcion, args.semilla)
    if salida.exists():
        shutil.rmtree(salida)
    for c in CONJUNTOS:
        (salida / "images" / c).mkdir(parents=True)
        (salida / "labels" / c).mkdir(parents=True)
    (salida / "meta").mkdir()
    filas = []
    for s, nombres in sorted(escenas.items()):
        c = asignacion[s]
        for n in nombres:
            shutil.copy2(crudo / "images" / f"{n}.jpg", salida / "images" / c / f"{n}.jpg")
            shutil.copy2(crudo / "labels" / f"{n}.txt", salida / "labels" / c / f"{n}.txt")
            shutil.copy2(crudo / "meta" / f"{n}.json", salida / "meta" / f"{n}.json")
            m = metas[n]
            filas.append(dict(conjunto=c, imagen=f"{n}.jpg", escena=s, camara=m["camara"], fecha=m["clima"]["fecha"],
                              hora=m["clima"]["hora"], clima=m["clima"]["clima"], lluvia=m["clima"]["intensidad_lluvia"],
                              ocupacion=m["escena"]["ocupacion"], motos=m["motos"]))
    with open(salida / "escenas.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    (salida / "data.yaml").write_text(
        "# Dataset sintético del parqueadero de motos (pipeline/armar_dataset.py)\n"
        f"path: {salida.resolve().as_posix()}\ntrain: images/train\nval: images/val\ntest: images/test\n"
        "names:\n  0: moto\n", encoding="utf-8")
    est_total = estadisticas(filas, metas)
    est = {c: estadisticas([f for f in filas if f["conjunto"] == c], {n: metas[n] for n in metas
                                                                       if asignacion[int(n[1:6])] == c}) for c in CONJUNTOS}
    readme(salida, est_total, est, filas, metas, args.proporcion, args.semilla)
    # Comprobación: ninguna escena en dos conjuntos y cada imagen con su etiqueta.
    vistas = defaultdict(set)
    for f in filas:
        vistas[f["escena"]].add(f["conjunto"])
    assert all(len(v) == 1 for v in vistas.values()), "una escena quedó en dos conjuntos"
    for c in CONJUNTOS:
        imgs = {p.stem for p in (salida / "images" / c).glob("*.jpg")}
        labs = {p.stem for p in (salida / "labels" / c).glob("*.txt")}
        assert imgs == labs, f"{c}: imágenes y etiquetas no coinciden"
    print(f"{est_total['imagenes']} imágenes de {len(escenas)} escenas en {salida}: "
          + ", ".join(f"{c} {est[c]['imagenes']} ({est[c]['imagenes'] / est_total['imagenes']:.0%})" for c in CONJUNTOS)
          + f"; {est_total['motos']} motos; climas {dict(Counter(f['clima'] for f in filas))}")


if __name__ == "__main__":
    main()
