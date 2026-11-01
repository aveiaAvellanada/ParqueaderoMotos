"""Descomprime los zip de vegetación y piso (descargados por Camilo en eco/) en Recursos/eco/<nombre>/.

Uso: pipeline\.venv\Scripts\python.exe -I Scripts\descomprimir_eco.py [carpeta_con_zips]   (por defecto eco/)

Mismo criterio que descomprimir_motos.py: no toca los zip y solo extrae modelo, texturas y license.txt.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from descomprimir_motos import RAIZ, descomprimir  # noqa: E402

DESTINO = RAIZ / "Recursos" / "eco"

if __name__ == "__main__":
    descomprimir(Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "eco", DESTINO)
