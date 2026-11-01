"""Conversor mínimo glTF 2.0 (.gltf + .bin) -> OBJ, para importar modelos con StaticMeshTools.import_file
(que solo acepta FBX y OBJ).

- Aplica las transformaciones de los nodos (matrix o TRS) y pasa de metros a centímetros.
- Escribe en ejes de Unreal con una rotación pura: lado horizontal más largo -> X, el otro -> Y, arriba -> Z.
  El importador de OBJ de Unreal solo invierte Y (mano derecha -> izquierda), así que el modelo queda de pie
  y sin espejar. Si el frente queda hacia -X se corrige con YAW_MALLA del modelo (motos.py).
- Un grupo `usemtl mat_<i>` por material de glTF y su `.mtl` (-> un slot de material por cada uno en Unreal).
- Solo primitivas de triángulos (mode 4); omite puntos y líneas.
- UV: glTF tiene el origen arriba y OBJ abajo, así que se escribe v' = 1 - v.

Devuelve la descripción de los materiales del glTF para crear las instancias en Unreal.
"""
import base64
import json
from pathlib import Path

import numpy as np

ALTURA_HUELLA = 40.0   # cm: lo que está más bajo que esto cuenta como huella en el suelo
TIPOS = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
COMPONENTES = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def _buffers(d, carpeta):
    out = []
    for b in d["buffers"]:
        uri = b["uri"]
        if uri.startswith("data:"):
            out.append(base64.b64decode(uri.split(",", 1)[1]))
        else:
            out.append((carpeta / uri).read_bytes())
    return out


def _accessor(d, bufs, i):
    a = d["accessors"][i]
    if "sparse" in a:
        raise ValueError("accessors sparse no soportados")
    vista = d["bufferViews"][a["bufferView"]]
    tipo = np.dtype(TIPOS[a["componentType"]])
    n_comp = COMPONENTES[a["type"]]
    inicio = vista.get("byteOffset", 0) + a.get("byteOffset", 0)
    paso = vista.get("byteStride", 0) or tipo.itemsize * n_comp
    datos = bufs[vista["buffer"]]
    if paso == tipo.itemsize * n_comp:
        arr = np.frombuffer(datos, tipo, a["count"] * n_comp, inicio).reshape(a["count"], n_comp)
    else:
        arr = np.lib.stride_tricks.as_strided(np.frombuffer(datos, np.uint8, offset=inicio),
                                              (a["count"], n_comp * tipo.itemsize), (paso, 1)).copy().view(tipo)
    arr = arr.astype(np.float64)
    if a.get("normalized"):
        arr /= np.iinfo(tipo).max
    return arr


def _matriz_nodo(n):
    if "matrix" in n:
        return np.array(n["matrix"], float).reshape(4, 4).T
    t = np.array(n.get("translation", [0, 0, 0]), float)
    x, y, z, w = n.get("rotation", [0, 0, 0, 1])
    s = np.array(n.get("scale", [1, 1, 1]), float)
    r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    m = np.eye(4)
    m[:3, :3] = r * s
    m[:3, 3] = t
    return m


def descartar_pisos(trozos):
    """Quita piezas planas (alto < 1 % de su lado) más grandes que el resto del modelo: pisos o fondos de la
    presentación en Sketchfab. Devuelve cuántas quitó."""
    def ext(pos):
        e = pos.max(0) - pos.min(0)
        return e, max(e[0], e[2])

    planas, resto = [], []
    for mat, lista in trozos.items():
        for k, t in enumerate(lista):
            e, horiz = ext(t[0])
            (planas if e[1] < 0.01 * horiz else resto).append((mat, k, horiz))
    if not resto:
        return 0
    todo_resto = np.vstack([trozos[m][k][0] for m, k, _ in resto])
    lado_resto = max(np.ptp(todo_resto[:, 0]), np.ptp(todo_resto[:, 2]))
    quitar = {(m, k) for m, k, horiz in planas if horiz > 1.5 * lado_resto}
    for mat in list(trozos):
        trozos[mat] = [t for k, t in enumerate(trozos[mat]) if (mat, k) not in quitar]
        if not trozos[mat]:
            del trozos[mat]
    return len(quitar)


def cargar_trozos(gltf, escala=100.0, solo=None):
    """Lee `gltf` y devuelve (trozos, d): trozos = {material: [(pos, nrm, uv, idx), ...]} con las posiciones ya
    transformadas por los nodos y en centímetros (ejes de glTF, Y arriba); d = el JSON del glTF. Con `solo` (índice
    de nodo) toma solo las mallas de ese nodo y sus hijos (p. ej. una planta de un paquete)."""
    gltf = Path(gltf)
    d = json.loads(gltf.read_text(encoding="utf-8"))
    bufs = _buffers(d, gltf.parent)
    escena = d["scenes"][d.get("scene", 0)]
    trozos = {}   # material -> lista de (pos, nrm, uv, idx)

    def recorrer(i, padre, dentro):
        n = d["nodes"][i]
        m = padre @ _matriz_nodo(n)
        dentro = dentro or solo is None or i == solo
        if "mesh" in n and dentro:
            normal_m = np.linalg.inv(m[:3, :3]).T
            espejo = np.linalg.det(m[:3, :3]) < 0
            for p in d["meshes"][n["mesh"]]["primitives"]:
                if p.get("mode", 4) != 4 or "POSITION" not in p["attributes"]:
                    continue
                pos = _accessor(d, bufs, p["attributes"]["POSITION"])
                pos = (np.c_[pos, np.ones(len(pos))] @ m.T)[:, :3] * escala
                nrm = uv = None
                if "NORMAL" in p["attributes"]:
                    nrm = _accessor(d, bufs, p["attributes"]["NORMAL"]) @ normal_m.T
                    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
                if "TEXCOORD_0" in p["attributes"]:
                    uv = _accessor(d, bufs, p["attributes"]["TEXCOORD_0"])
                idx = (_accessor(d, bufs, p["indices"]).astype(np.int64).reshape(-1, 3) if "indices" in p
                       else np.arange(len(pos)).reshape(-1, 3))
                if espejo:   # una escala negativa invierte el sentido de los triángulos
                    idx = idx[:, ::-1]
                trozos.setdefault(p.get("material", -1), []).append((pos, nrm, uv, idx))
        for h in n.get("children", []):
            recorrer(h, m, dentro)

    for raiz in escena["nodes"]:
        recorrer(raiz, np.eye(4), False)
    return trozos, d


def convertir(gltf, obj, escala=100.0, largo_objetivo=None):
    """Convierte `gltf` a `obj`. Devuelve {'materiales': [...], 'triangulos': n, 'slots': [...], 'caja': ...}.

    Con `largo_objetivo` (cm) además normaliza: centra el modelo en planta (X, Z de glTF), lo apoya en Y = 0
    y lo escala para que su lado horizontal más largo mida eso. Muchos modelos de Sketchfab traen
    transformaciones o unidades arbitrarias.
    """
    gltf, obj = Path(gltf), Path(obj)
    trozos, d = cargar_trozos(gltf, escala)
    descartadas = descartar_pisos(trozos)

    todas = np.vstack([t[0] for lista in trozos.values() for t in lista])
    mn, mx = todas.min(0), todas.max(0)
    if largo_objetivo:
        centro = np.array([(mn[0] + mx[0]) / 2, mn[1], (mn[2] + mx[2]) / 2])
        factor = largo_objetivo / max(mx[0] - mn[0], mx[2] - mn[2])
    else:
        centro, factor = np.zeros(3), 1.0
    # Rotación glTF (Y arriba) -> ejes de escritura (Z arriba), con el lado largo en X. det = +1 (sin espejo).
    if mx[2] - mn[2] >= mx[0] - mn[0]:
        rot = np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]], float)     # (gZ, gX, gY)
    else:
        rot = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)    # (gX, -gZ, gY)
    for lista in trozos.values():
        for k, (pos, nrm, uv, idx) in enumerate(lista):
            lista[k] = (((pos - centro) * factor) @ rot.T, nrm @ rot.T if nrm is not None else None, uv, idx)
    todas = np.vstack([t[0] for lista in trozos.values() for t in lista])
    mn, mx = todas.min(0), todas.max(0)
    # Huella en el suelo: lo que está por debajo de ALTURA_HUELLA (ruedas, bajos), sin espejos ni manubrio.
    bajas = todas[todas[:, 2] < mn[2] + ALTURA_HUELLA]
    huella = [bajas[:, :2].min(0).round(2).tolist(), bajas[:, :2].max(0).round(2).tolist()]
    triangulos = escribir_obj(trozos, obj, gltf.name)
    return {"materiales": describir_materiales(d), "triangulos": triangulos, "slots": sorted(trozos),
            "caja_cm": [mn.round(2).tolist(), mx.round(2).tolist()], "huella_suelo_cm": huella,
            "pisos_descartados": descartadas}


def _nombre_mat(mat):
    """Nombre del grupo: el índice del material de glTF (-1 = sin material) o una clave de texto."""
    if isinstance(mat, str):
        return mat
    return mat if mat >= 0 else "ninguno"


def escribir_obj(trozos, obj, origen=""):
    """Escribe los trozos (ya en ejes de Unreal, Z arriba, cm) en `obj` y su .mtl. Devuelve los triángulos."""
    obj = Path(obj)
    lineas_v, lineas_vt, lineas_vn, caras = [], [], [], []
    nv = nvt = nvn = 0
    triangulos = 0
    for mat, lista in sorted(trozos.items()):
        caras.append(f"usemtl mat_{_nombre_mat(mat)}\n")
        for pos, nrm, uv, idx in lista:
            lineas_v.append(pos)
            if nrm is not None:
                lineas_vn.append(nrm)
            if uv is not None:
                lineas_vt.append(np.c_[uv[:, 0], 1.0 - uv[:, 1]])
            f = idx + 1
            fv = f + nv
            partes = [fv.astype(str)]
            if uv is not None:
                partes.append((f + nvt).astype(str))
            if nrm is not None:
                if uv is None:
                    partes.append(np.full_like(fv, -1).astype(str))
                partes.append((f + nvn).astype(str))
            if len(partes) == 1:
                txt = [" ".join(fila) for fila in partes[0]]
            else:
                comp = partes[0]
                for k, pt in enumerate(partes[1:], 1):
                    sep = "/" if not (k == 1 and uv is None) else "/"
                    comp = np.char.add(np.char.add(comp, sep), pt)
                comp = np.char.replace(comp, "/-1/", "//")
                txt = [" ".join(fila) for fila in comp]
            caras.append("\n".join("f " + t for t in txt) + "\n")
            nv += len(pos)
            nvt += len(uv) if uv is not None else 0
            nvn += len(nrm) if nrm is not None else 0
            triangulos += len(idx)

    mtl = obj.with_suffix(".mtl")
    with open(mtl, "w", encoding="utf-8", newline="\n") as fh:
        for mat in sorted(trozos):
            fh.write(f"newmtl mat_{_nombre_mat(mat)}\nKd 0.8 0.8 0.8\n\n")
    with open(obj, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(f"# Convertido desde {origen} por Scripts/gltf_a_obj.py\nmtllib {mtl.name}\n")
        for arr in lineas_v:
            np.savetxt(fh, arr, fmt="v %.4f %.4f %.4f")
        for arr in lineas_vt:
            np.savetxt(fh, arr, fmt="vt %.6f %.6f")
        for arr in lineas_vn:
            np.savetxt(fh, arr, fmt="vn %.5f %.5f %.5f")
        fh.writelines(caras)
    return triangulos


def describir_materiales(d):
    """Materiales del glTF (texturas, factores, si es vidrio o transparente) para crear las instancias."""
    imagenes = [im.get("uri") for im in d.get("images", [])]
    texturas = [imagenes[t["source"]] if "source" in t else None for t in d.get("textures", [])]
    materiales = []
    for i, mt in enumerate(d.get("materials", [])):
        pbr = mt.get("pbrMetallicRoughness", {})
        ext = mt.get("extensions", {})

        def tex(info):
            return texturas[info["index"]] if info and info.get("index") is not None else None

        # Modelos viejos con KHR_materials_pbrSpecularGlossiness: el color base está en diffuseTexture/Factor.
        sg = ext.get("KHR_materials_pbrSpecularGlossiness", {})
        materiales.append(dict(
            indice=i, slot=f"mat_{i}", nombre=mt.get("name", f"mat_{i}"),
            base_color=pbr.get("baseColorFactor", sg.get("diffuseFactor", [1, 1, 1, 1])),
            base_tex=tex(pbr.get("baseColorTexture") or sg.get("diffuseTexture")),
            metalico=pbr.get("metallicFactor", 1.0), rugosidad=pbr.get("roughnessFactor", 1.0),
            mr_tex=tex(pbr.get("metallicRoughnessTexture")),
            normal_tex=tex(mt.get("normalTexture")),
            emisivo=mt.get("emissiveFactor", [0, 0, 0]), emisivo_tex=tex(mt.get("emissiveTexture")),
            vidrio=mt.get("alphaMode") == "BLEND" or "KHR_materials_transmission" in ext,
            alfa=mt.get("alphaMode", "OPAQUE"), doble_cara=mt.get("doubleSided", False),
            sin_luz="KHR_materials_unlit" in ext,
        ))
    return materiales


if __name__ == "__main__":
    import sys
    r = convertir(sys.argv[1], sys.argv[2], largo_objetivo=float(sys.argv[3]) if len(sys.argv) > 3 else None)
    print(r["triangulos"], "triangulos;", len(r["materiales"]), "materiales; slots", r["slots"], "caja", r["caja_cm"])
