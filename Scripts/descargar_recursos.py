"""Descarga las texturas CC0 que usan los materiales del parqueadero (Poly Haven y ambientCG).

Uso: pipeline\\.venv\\Scripts\\python.exe -I Scripts\\descargar_recursos.py

Guarda cada recurso en su propia carpeta dentro de Recursos/texturas/ (fuera de git). De los zip de
ambientCG solo extrae los mapas que se usan. Si un archivo ya existe con el tamaño correcto, no lo baja otra vez.
Fuentes y licencias: docs/CREDITOS.md.
"""
import io
import urllib.request
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "Recursos" / "texturas"
UA = {"User-Agent": "ParqueaderoMotos/1.0 (proyecto universitario)"}
PH = "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k"

# recurso: [(nombre local, URL)] ; los zip se indican con la lista de mapas a extraer
ARCHIVOS = {
    "gravel_embedded_concrete": [
        ("color.jpg", f"{PH}/gravel_embedded_concrete/gravel_embedded_concrete_diff_2k.jpg"),
        ("normal_dx.jpg", f"{PH}/gravel_embedded_concrete/gravel_embedded_concrete_nor_dx_2k.jpg"),
        ("rugosidad.jpg", f"{PH}/gravel_embedded_concrete/gravel_embedded_concrete_rough_2k.jpg"),
    ],
    "concrete_floor_painted": [
        ("color.jpg", f"{PH}/concrete_floor_painted/concrete_floor_painted_diff_2k.jpg"),
    ],
}
ZIPS = {
    "Concrete046": "https://ambientcg.com/get?file=Concrete046_2K-JPG.zip",
    "Paint006": "https://ambientcg.com/get?file=Paint006_2K-JPG.zip",
}
MAPAS_ZIP = {"_Color.jpg": "color.jpg", "_NormalDX.jpg": "normal_dx.jpg", "_Roughness.jpg": "rugosidad.jpg"}


def bajar(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
        return r.read()


def main():
    for recurso, archivos in ARCHIVOS.items():
        carpeta = DESTINO / recurso
        carpeta.mkdir(parents=True, exist_ok=True)
        for nombre, url in archivos:
            ruta = carpeta / nombre
            if ruta.exists() and ruta.stat().st_size > 0:
                print(f"  ya estaba: {recurso}/{nombre}")
                continue
            datos = bajar(url)
            ruta.write_bytes(datos)
            print(f"  {recurso}/{nombre}: {len(datos) / 1e6:.1f} MB")
    for recurso, url in ZIPS.items():
        carpeta = DESTINO / recurso
        if all((carpeta / n).exists() for n in MAPAS_ZIP.values()):
            print(f"  ya estaba: {recurso}")
            continue
        carpeta.mkdir(parents=True, exist_ok=True)
        datos = bajar(url)
        print(f"  {recurso}.zip: {len(datos) / 1e6:.1f} MB")
        with zipfile.ZipFile(io.BytesIO(datos)) as z:
            for miembro in z.namelist():
                base = miembro.replace("\\", "/").rsplit("/", 1)[-1]   # sin rutas dentro del zip
                for sufijo, nombre in MAPAS_ZIP.items():
                    if base.endswith(sufijo):
                        (carpeta / nombre).write_bytes(z.read(miembro))
                        print(f"    {base} -> {recurso}/{nombre}")
    print("Listo:", DESTINO)


if __name__ == "__main__":
    main()
