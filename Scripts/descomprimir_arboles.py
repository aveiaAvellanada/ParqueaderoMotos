"""Descomprime los zip de árboles (glTF de Sketchfab, descargados por Camilo en trees/) en Recursos/arboles/<nombre>/.

Uso: pipeline\\.venv\\Scripts\\python.exe -I Scripts\\descomprimir_arboles.py [carpeta_con_zips]   (por defecto trees/)

Mismo criterio que descomprimir_motos.py: no toca los zip y solo extrae modelo, texturas y license.txt.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from descomprimir_motos import RAIZ, descomprimir  # noqa: E402

DESTINO = RAIZ / "Recursos" / "arboles"

if __name__ == "__main__":
    descomprimir(Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "trees", DESTINO)
