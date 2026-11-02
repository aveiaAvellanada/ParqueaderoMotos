"""Muestra en vivo el avance de la generación del dataset. Solo lee archivos: no toca Unreal ni la captura.

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\progreso.py [--total 1002] [--carpeta dataset\\crudo]
Se actualiza cada 10 s; se cierra con Ctrl+C sin afectar la generación.
"""
import argparse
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--total", type=int, default=1002)
    ap.add_argument("--carpeta", default="dataset/crudo")
    args = ap.parse_args()
    carpeta = RAIZ / args.carpeta
    log = carpeta.with_name(f"{carpeta.name}_log.txt")
    try:
        while True:
            print("\033[2J\033[H", end="")
            print(f"Generación del dataset, {datetime.now().strftime('%H:%M:%S')}\n")
            medir(carpeta, log, args.total)
            print("\nSe actualiza cada 10 s. Ctrl+C cierra esto sin afectar la generación.")
            time.sleep(10)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
