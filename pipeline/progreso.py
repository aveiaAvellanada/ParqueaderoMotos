"""Muestra en vivo el avance de la generación del dataset o del entrenamiento. Solo lee archivos: no toca Unreal,
la captura ni el entrenamiento.

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\progreso.py [--total 1002] [--carpeta dataset\\crudo]
     pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\progreso.py --entreno prueba
     pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\progreso.py --total 3000 --despues final
Con --despues muestra la generación y, cuando llega al total, pasa al entrenamiento de ese nombre.
Se actualiza cada 10 s; se cierra con Ctrl+C sin afectar lo que esté corriendo.
"""
import argparse
import csv
import re
import time
from datetime import datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ULTIMAS = 30                    # escenas con las que se estima el ritmo


def duracion(segundos):
    h, resto = divmod(int(segundos), 3600)
    return f"{h} h {resto // 60:02d} min"


def medir(carpeta, log, total):
    imagenes = sorted((carpeta / "images").glob("*.jpg"), key=lambda p: p.stat().st_mtime)
    hechas = len(imagenes)
    lineas = log.read_text(encoding="utf-8", errors="replace").splitlines() if log.exists() else []
    escenas = [ln for ln in lineas if ln.startswith("Escena ") and re.search(r"\((\d+) s\)$", ln)]
    errores = [ln for ln in lineas if "Error" in ln or "Traceback" in ln]
    barra = "#" * (30 * hechas // total) + "-" * (30 - 30 * hechas // total)
    print(f"[{barra}] {hechas} de {total} imágenes ({hechas / total:.1%})")
    if not escenas or not imagenes:
        print("Todavía no hay escenas.")
        return
    tiempos = [int(re.search(r"\((\d+) s\)$", ln).group(1)) for ln in escenas[-ULTIMAS:]]
    por_escena = sum(tiempos) / len(tiempos)
    faltan = max(total - hechas, 0) / 3 * por_escena
    print(f"Tiempo transcurrido: {duracion(imagenes[-1].stat().st_mtime - imagenes[0].stat().st_mtime)}")
    print(f"Ritmo: {por_escena:.0f} s por escena (últimas {len(tiempos)})")
    if hechas >= total:
        print("Terminó.")
    else:
        print(f"Falta: {duracion(faltan)}, terminaría hacia las {(datetime.now() + timedelta(seconds=faltan)).strftime('%H:%M')}")
    print(f"\nÚltima imagen hace {time.time() - imagenes[-1].stat().st_mtime:.0f} s")
    print(escenas[-1])
    if errores:
        print(f"\nATENCIÓN, el registro tiene errores: {errores[-1][:110]}")


def medir_entreno(nombre):
    """Avance de pipeline/entrenar.py: una línea por época y, al final, la evaluación por franja de luz."""
    log = RAIZ / "dataset" / f"entreno_{nombre}_log.txt"
    lineas = log.read_text(encoding="utf-8", errors="replace").splitlines() if log.exists() else []
    epocas = [ln for ln in lineas if ln.startswith("Época ")]
    for ln in epocas[-12:]:
        print(ln)
    if not epocas:
        print("Todavía no termina la primera época.")
        return
    evaluacion = [ln for ln in lineas if re.match(r"\w+: \d+ imágenes", ln)]
    if evaluacion:
        print("\nTerminó. Evaluación con el conjunto de prueba:")
        print("\n".join(evaluacion))
        return
    hecha, total = map(int, re.match(r"Época (\d+)/(\d+)", epocas[-1]).groups())
    with open(RAIZ / "runs" / "motos" / nombre / "results.csv", encoding="utf-8") as f:
        tiempos = [float(fila["time"]) for fila in csv.DictReader(f)]
    por_epoca = tiempos[-1] / len(tiempos)
    faltan = (total - hecha) * por_epoca
    print(f"\n{por_epoca / 60:.1f} min por época. Falta como máximo {duracion(faltan)}, "
          f"hasta las {(datetime.now() + timedelta(seconds=faltan)).strftime('%H:%M')}; puede parar antes si deja de mejorar.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--total", type=int, default=1002)
    ap.add_argument("--carpeta", default="dataset/crudo")
    ap.add_argument("--entreno", help="nombre del entrenamiento, en vez de la generación")
    ap.add_argument("--despues", help="entrenamiento que sigue a la generación")
    args = ap.parse_args()
    carpeta = RAIZ / args.carpeta
    log = carpeta.with_name(f"{carpeta.name}_log.txt")
    try:
        while True:
            print("\033[2J\033[H", end="")
            entreno = args.entreno
            if args.despues and len(list((carpeta / "images").glob("*.jpg"))) >= args.total:
                entreno = args.despues
            print(f"{'Entrenamiento' if entreno else 'Generación del dataset'}, {datetime.now().strftime('%H:%M:%S')}\n")
            if entreno:
                medir_entreno(entreno)
            else:
                medir(carpeta, log, args.total)
            print("\nSe actualiza cada 10 s. Ctrl+C cierra esto sin afectar lo que esté corriendo.")
            time.sleep(10)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
