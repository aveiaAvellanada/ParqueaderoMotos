"""Mallas de los 12 árboles: una por árbol, ajustada a lo que pidió Camilo (entorno_parqueadero.arboles()).

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\arboles_mallas.py      (no necesita el editor)

Para cada árbol toma su modelo de Recursos/arboles/<modelo>/scene.gltf (descomprimir_arboles.py) y:
1. Lo pone de pie (Z arriba) con la base del tronco en el origen.
2. Escala en vertical por tramos: de la raíz a las primeras ramas del modelo -> la altura de las primeras ramas
   pedida (3,5 m o 3 m); de ahí a la punta -> el resto de la altura. Así el tronco libre y el alto total quedan
   exactos aunque el modelo tenga otras proporciones.
3. Escala en horizontal para que el radio de la copa (percentil 97 de las hojas) sea el pedido.
4. Lo gira (yaw) para que los árboles del mismo modelo no se vean iguales.
5. Poda: quita las hojas y ramas (por encima de las primeras ramas) que queden a menos de PODA_HOLGURA del eje
   del poste indicado, del lado del poste (el árbol 2 "no tapa la cámara").
Escribe Recursos/arboles_obj/<Arbol_NN>/modelo.obj (+ .mtl, en coordenadas del OBJ: Y invertida respecto a
Unreal) y Scripts/datos/arboles_mallas.json (medidas finales, materiales y hojas más cercanas a cada lente y
reflector). El OBJ queda con el pivote en la base del tronco: el actor se pone en (x, y, 0) sin giro.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
from entorno_parqueadero import POSTES, POSTE_DIAMETRO, arboles, puntos_protegidos  # noqa: E402
from gltf_a_obj import cargar_trozos, describir_materiales, escribir_obj  # noqa: E402

FUENTES = RAIZ / "Recursos" / "arboles"
SALIDA = RAIZ / "Recursos" / "arboles_obj"
RUTA_DATOS = RAIZ / "Scripts" / "datos" / "arboles_mallas.json"
ROT = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)    # glTF (Y arriba) -> Z arriba, sin espejo
PODA_HOLGURA = 80             # cm desde el eje del poste


def medir_modelo(modelo):
    """Medidas del modelo de pie (cm): eje del tronco, base, alto, primeras ramas y radio de copa."""
    trozos, d = cargar_trozos(FUENTES / modelo / "scene.gltf")
    mats = describir_materiales(d)
    hojas = np.vstack([t[0] for m, l in trozos.items() for t in l if es_hoja(mats, m)]) @ ROT.T
    tronco = np.vstack([t[0] for m, l in trozos.items() for t in l if not es_hoja(mats, m)]) @ ROT.T
    z0 = min(hojas[:, 2].min(), tronco[:, 2].min())
    alto = max(hojas[:, 2].max(), tronco[:, 2].max()) - z0
    base = tronco[tronco[:, 2] < z0 + 0.03 * alto]
    eje = base[:, :2].mean(0)
    r_base = np.percentile(np.linalg.norm(base[:, :2] - eje, axis=1), 90)
    # Primeras ramas: donde el tronco (con sus ramas) se ensancha al doble de la base, o donde empiezan las
    # hojas, lo que esté más abajo.
    rad = np.linalg.norm(tronco[:, :2] - eje, axis=1)
    zt = tronco[:, 2] - z0
    ramas = alto
    for a in np.linspace(0.05 * alto, alto, 80):
        sel = (zt >= a) & (zt < a + alto / 80)
        if sel.any() and rad[sel].max() > 2 * r_base:
            ramas = a
            break
    ramas = min(ramas, np.percentile(hojas[:, 2] - z0, 1))
    r_copa = np.percentile(np.linalg.norm(hojas[:, :2] - eje, axis=1), 97)
    return dict(eje=eje, z0=z0, alto=alto, ramas=ramas, r_copa=r_copa, r_base=r_base,
                proporcion=r_copa / (alto - ramas))


def es_hoja(mats, m):
    return m >= 0 and mats[m]["alfa"] != "OPAQUE"


def transformar(pos, med, a):
    """Posiciones del modelo (glTF, cm) -> marco de Unreal del árbol (base del tronco en el origen)."""
    p = pos @ ROT.T
    p[:, :2] -= med["eje"]
    z = p[:, 2] - med["z0"]
    fz_bajo = a["ramas"] / med["ramas"]
    fz_alto = (a["alto"] - a["ramas"]) / (med["alto"] - med["ramas"])
    zn = np.where(z <= med["ramas"], z * fz_bajo, a["ramas"] + (z - med["ramas"]) * fz_alto)
    # Horizontal: la copa escala al radio pedido y el tronco a un grosor natural para el alto del árbol; entre
    # 1,2 y 3,2 veces el radio de la base se pasa de una escala a la otra (sin cortar las ramas).
    fh = a["radio"] / med["r_copa"]
    fh_t = float(np.clip(diametro_tronco(a["alto"]) / 2 / med["r_base"], 0.6 * fh, 1.6 * fh))
    r = np.hypot(p[:, 0], p[:, 1])
    w = np.clip((r - 1.2 * med["r_base"]) / (2.0 * med["r_base"]), 0, 1)
    f = fh_t + (fh - fh_t) * w
    c, s = math.cos(math.radians(a["yaw"])), math.sin(math.radians(a["yaw"]))
    x, y = p[:, 0] * f, p[:, 1] * f
    # Marco del OBJ (mano derecha) = Unreal con Y invertida: girar yaw en Unreal es girar -yaw aquí.
    return np.c_[x * c + y * s, -x * s + y * c, zn], (f, fz_bajo, fz_alto)


def diametro_tronco(alto):
    """Diámetro natural del tronco en la base (cm) según el alto del árbol: ~57 cm a 12 m, ~36 cm a 6 m."""
    return 15 + 3.5 * alto / 100


def preparar(a):
    med = medir_modelo(a["modelo"])
    trozos, d = cargar_trozos(FUENTES / a["modelo"] / "scene.gltf")
    mats = describir_materiales(d)
    poste = next((p for p in POSTES if a.get("poda") and p["poste"] == a["poda"]["poste"]), None)
    salida = {}
    quitados = 0
    hojas_ue = []
    for m, lista in trozos.items():
        nuevos = []
        for pos, nrm, uv, idx in lista:
            p, (fh, fzb, fza) = transformar(pos, med, a)
            n = None
            if nrm is not None:
                n = nrm @ ROT.T
                c, s = math.cos(math.radians(a["yaw"])), math.sin(math.radians(a["yaw"]))
                n = np.c_[n[:, 0] / fh, n[:, 1] / fh, n[:, 2] / np.where(p[:, 2] <= a["ramas"], fzb, fza)[:, None].ravel()]
                n = np.c_[n[:, 0] * c + n[:, 1] * s, -n[:, 0] * s + n[:, 1] * c, n[:, 2]]
                n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
            if poste is not None:
                # Plano vertical perpendicular a la línea tronco-poste, a PODA_HOLGURA de la cara del poste: se
                # quita lo que queda del lado del poste (en Unreal el vértice está en (x, -y)).
                dx, dy = poste["x"] - a["x"], poste["y"] - a["y"]
                dist = math.hypot(dx, dy)
                avance = (p[:, 0] * dx - p[:, 1] * dy) / dist
                cerca = avance > dist - POSTE_DIAMETRO / 2 - PODA_HOLGURA
                quitar = (cerca & (p[:, 2] > a["ramas"]))[idx].any(1)
                quitados += int(quitar.sum())
                idx = idx[~quitar]
            if len(idx):
                nuevos.append((p, n, uv, idx))
                if es_hoja(mats, m):
                    usados = np.unique(idx)
                    hojas_ue.append(np.c_[a["x"] + p[usados, 0], a["y"] - p[usados, 1], p[usados, 2]])
        if nuevos:
            salida[m] = nuevos
    carpeta = SALIDA / a["nombre"]
    carpeta.mkdir(parents=True, exist_ok=True)
    tri = escribir_obj(salida, carpeta / "modelo.obj", f"{a['modelo']}/scene.gltf")
    todas = np.vstack([np.c_[a["x"] + t[0][:, 0], a["y"] - t[0][:, 1], t[0][:, 2]] for l in salida.values() for t in l])
    hojas = np.vstack(hojas_ue)
    base = todas[todas[:, 2] < 50]
    r_hojas = np.linalg.norm(hojas[:, :2] - (a["x"], a["y"]), axis=1)
    cercanas = {}
    for px, py, pz, nombre in puntos_protegidos():
        dist = float(np.linalg.norm(hojas - (px, py, pz), axis=1).min())
        if dist < 600:
            cercanas[nombre] = round(dist)
    return dict(
        nombre=a["nombre"], modelo=a["modelo"], triangulos=tri, triangulos_podados=quitados,
        slots=[f"mat_{m}" for m in sorted(salida)],
        materiales=[dict(m, hoja=es_hoja(mats, m["indice"])) for m in mats if m["indice"] in salida],
        alto=round(float(todas[:, 2].max()), 1),
        hojas_desde=round(float(np.percentile(hojas[:, 2], 1)), 1),
        radio_copa=round(float(np.percentile(r_hojas, 97)), 1), radio_max=round(float(r_hojas.max()), 1),
        radio_tronco=round(float(np.percentile(np.hypot(*(base[:, :2] - (a["x"], a["y"])).T), 90)), 1),
        caja=[todas.min(0).round(1).tolist(), todas.max(0).round(1).tolist()],
        copa=dict(z0=round(float(np.percentile(hojas[:, 2], 2)), 1), z1=round(float(hojas[:, 2].max()), 1),
                  cx=round(float(np.median(hojas[:, 0])), 1), cy=round(float(np.median(hojas[:, 1])), 1),
                  r=round(float(np.percentile(np.linalg.norm(hojas[:, :2] - np.median(hojas[:, :2], 0), axis=1), 90)), 1)),
        hojas_cercanas_cm=cercanas,
        modelo_medidas={k: (round(float(v), 2) if np.isscalar(v) else np.round(v, 2).tolist()) for k, v in med.items()},
    )


def main():
    datos = {}
    for a in arboles():
        r = preparar(a)
        datos[a["nombre"]] = dict(r, x=a["x"], y=a["y"], pedido=dict(alto=a["alto"], ramas=a["ramas"], radio=a["radio"]))
        print(f"{a['nombre']} ({a['modelo'][-2:]}): alto {r['alto'] / 100:.2f} m (pedido {a['alto'] / 100:.1f}), "
              f"hojas desde {r['hojas_desde'] / 100:.2f} m, radio copa {r['radio_copa'] / 100:.2f} m "
              f"(pedido {a['radio'] / 100:.2f}, max {r['radio_max'] / 100:.2f}), tronco Ø {2 * r['radio_tronco']:.0f} cm, "
              f"{r['triangulos']} tri" + (f", {r['triangulos_podados']} podados" if r["triangulos_podados"] else "")
              + (f"; hojas cerca de {r['hojas_cercanas_cm']}" if r["hojas_cercanas_cm"] else ""))
    RUTA_DATOS.write_text(json.dumps(datos, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
