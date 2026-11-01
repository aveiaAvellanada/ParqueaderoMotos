"""Descomprime los zip de motos (glTF de Sketchfab) en Recursos/motos/<nombre>/, uno por carpeta.

Uso: pipeline\\.venv\\Scripts\\python.exe -I Scripts\\descomprimir_motos.py [carpeta_con_zips]   (por defecto motos_glTF/)

No toca los zip originales. Solo extrae archivos de modelo, texturas y license.txt, sin rutas absolutas ni "..".
"""
import sys
import zipfile
from pathlib import Path, PurePosixPath

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "Recursos" / "motos"
PERMITIDOS = {".gltf", ".bin", ".glb", ".png", ".jpg", ".jpeg", ".txt", ".ktx2", ".webp"}


def descomprimir(origen, destino):
    """Extrae cada zip de `origen` en destino/<nombre del zip>/ (también lo usa descomprimir_arboles.py)."""
    zips = sorted(Path(origen).glob("*.zip"))
    if not zips:
        sys.exit(f"No hay zip en {origen}")
    for z in zips:
        carpeta = destino / z.stem
        carpeta.mkdir(parents=True, exist_ok=True)
        n = 0
        with zipfile.ZipFile(z) as f:
            for info in f.infolist():
                if info.is_dir():
                    continue
                ruta = PurePosixPath(info.filename.replace("\\", "/"))
                if ruta.is_absolute() or ".." in ruta.parts or ruta.suffix.lower() not in PERMITIDOS:
                    print(f"  omitido: {info.filename}")
                    continue
                salida = carpeta.joinpath(*ruta.parts)
                if not salida.resolve().is_relative_to(carpeta.resolve()):
                    print(f"  omitido (fuera de la carpeta): {info.filename}")
                    continue
                salida.parent.mkdir(parents=True, exist_ok=True)
                salida.write_bytes(f.read(info))
                n += 1
        print(f"{z.name}: {n} archivos -> {carpeta.relative_to(RAIZ)}")


def main():
    descomprimir(Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "motos_glTF", DESTINO)


if __name__ == "__main__":
    main()
