"""Hornea las personas a mallas estáticas, una por pose (sin el editor).

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\personas_mallas.py [--hoja salida.png]

StaticMeshTools.import_file solo acepta FBX/OBJ estáticos, así que cada pose se calcula aquí y se escribe como OBJ en
Recursos/personas_obj/<pose>/modelo.obj (después importar_personas.py):
- Nathan y Sophia (Renderpeople) tienen esqueleto: el mismo rig de 89 huesos, así que la caminata de Nathan también
  sirve para Sophia y las esperas de Sophia para Nathan. Las poses con moto (montado, a horcajadas, bajándose,
  empujando, sentado de lado) y la del celular se arman con cinemática inversa de dos huesos: el pie al piso o al
  posapiés, la mano al manubrio.
- Adrian, Jason, Ryan (de pie) y Mei (caminando) son estáticos: solo se orientan y se llevan a su altura.
Marco de cada malla: origen en el piso bajo la cadera, frente en +X; en el OBJ la izquierda es +Y porque el importador
invierte Y. Los pliegues del esqueleto son los de piel lineal (LBS): sirven para verlos desde 6 m de altura, no de cerca.
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gltf_a_obj import _accessor, _buffers, _matriz_nodo, cargar_trozos, describir_materiales, escribir_obj  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
FUENTES = RAIZ / "Recursos" / "personas"
SALIDA = RAIZ / "Recursos" / "personas_obj"
RUTA_DATOS = Path(__file__).resolve().parent / "datos" / "personas_mallas.json"

CUERPOS = {       # con esqueleto
    "nathan": dict(carpeta="nathan_animated_003_-_walking_3d_man", alto=176, casco=(0.02, 0.02, 0.025)),
    "sophia": dict(carpeta="sophia_animated_003_-_animated_3d_woman", alto=165, casco=(0.45, 0.03, 0.04)),
}
ESTATICOS = {     # adelante: dirección de la mirada en los ejes del glTF
    "adrian": dict(carpeta="adrian_a", alto=174, adelante=(0, 0, 1), actividad="de_pie"),
    "jason": dict(carpeta="jason", alto=172, adelante=(0, 0, 1), actividad="de_pie"),
    "ryan": dict(carpeta="ryan_full_body_scan", alto=178, adelante=(0, 0, 1), actividad="de_pie"),
    "mei": dict(carpeta="mei_posed_001_-_female_walking_business_model", alto=168, adelante=(1, 0, 0),
                actividad="caminando"),
}
FASES_CAMINATA = 6
ESPERAS = (1.0, 6.5, 12.0)     # s de la animación de Sophia

# Geometría nominal de una moto para las poses (cm; x medido desde la cadera del piloto, que va a X_ASIENTO del
# centro de la caja de la moto). Medida en los 11 modelos: asiento a 70-90 cm, manubrio a 100-110 cm.
ASIENTO_Z = 82
ALTURA_CADERA = ASIENTO_Z + 10  # articulación de la cadera sobre el asiento
MANUBRIO = (62.0, 32.0, 100.0)  # puño: adelante, a cada lado, altura
POSAPIES = (12.0, 19.0, 34.0)   # tobillo sobre el posapiés
EJES = {"x": np.array([1.0, 0, 0]), "y": np.array([0, 1.0, 0]), "z": np.array([0, 0, 1.0])}


def clave(nombre):
    """Nombre del hueso sin el prefijo del modelo ni el número: 'upperleg_l', 'spine_01', ..."""
    m = re.search(r"_(?:walking|idling)_(.+?)_\d+$", nombre)
    return m.group(1) if m else nombre


def rotacion(eje, grados):
    eje = np.asarray(eje, float) / np.linalg.norm(eje)
    a = math.radians(grados)
    k = np.array([[0, -eje[2], eje[1]], [eje[2], 0, -eje[0]], [-eje[1], eje[0], 0]])
    return np.eye(3) + math.sin(a) * k + (1 - math.cos(a)) * k @ k


def rotacion_minima(a, b):
    """La rotación más corta que lleva la dirección a a la dirección b."""
    a, b = np.asarray(a, float) / np.linalg.norm(a), np.asarray(b, float) / np.linalg.norm(b)
    c = float(a @ b)
    if c > 1 - 1e-9:
        return np.eye(3)
    eje = np.cross(a, b)
    if np.linalg.norm(eje) < 1e-9:
        eje = np.cross(a, [1, 0, 0]) if abs(a[0]) < 0.9 else np.cross(a, [0, 1, 0])
    return rotacion(eje, math.degrees(math.acos(max(-1.0, min(1.0, c)))))


class Cuerpo:
    """Malla con piel (posiciones, pesos, huesos) y esqueleto de un glTF, llevada al marco de la persona."""

    def __init__(self, nombre, cfg):
        self.nombre, self.cfg = nombre, cfg
        gltf = FUENTES / cfg["carpeta"] / "scene.gltf"
        self.d = d = json.loads(gltf.read_text(encoding="utf-8"))
        self.bufs = _buffers(d, gltf.parent)
        self.hijos = {i: n.get("children", []) for i, n in enumerate(d["nodes"])}
        self.indice = {clave(n.get("name", "")): i for i, n in enumerate(d["nodes"])}
        nodo = next(n for n in d["nodes"] if "skin" in n and "mesh" in n)
        skin = d["skins"][nodo["skin"]]
        self.huesos = skin["joints"]
        self.ibm = _accessor(d, self.bufs, skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
        p = d["meshes"][nodo["mesh"]]["primitives"][0]
        a = p["attributes"]
        self.pos = _accessor(d, self.bufs, a["POSITION"])
        self.nrm = _accessor(d, self.bufs, a["NORMAL"])
        self.uv = _accessor(d, self.bufs, a["TEXCOORD_0"])
        self.idx = _accessor(d, self.bufs, p["indices"]).astype(np.int64).reshape(-1, 3)
        self.j = _accessor(d, self.bufs, a["JOINTS_0"]).astype(np.int64)
        self.w = _accessor(d, self.bufs, a["WEIGHTS_0"])
        self.w /= self.w.sum(1, keepdims=True)
        self.materiales = describir_materiales(d)
        self.anim = self._leer_animacion()

        # Marco de la persona a partir del esqueleto en reposo (cm, frente +X, izquierda +Y, arriba +Z).
        g = self.globales({})
        pos0 = self._piel(np.stack([g[j] @ m for j, m in zip(self.huesos, self.ibm)]))
        cabeza, cadera = g[self.indice["head"]][:3, 3], g[self.indice["hip"]][:3, 3]
        arriba = (cabeza - cadera) / np.linalg.norm(cabeza - cadera)
        izq = g[self.indice["upperarm_l"]][:3, 3] - g[self.indice["upperarm_r"]][:3, 3]
        izq = izq - (izq @ arriba) * arriba
        izq /= np.linalg.norm(izq)
        frente = np.cross(izq, arriba)
        alturas = pos0 @ arriba
        esc = cfg["alto"] / (alturas.max() - alturas.min())
        self.marco = np.eye(4)
        self.marco[:3, :3] = np.stack([frente, izq, arriba]) * esc

    def _leer_animacion(self):
        canales = []
        anim = self.d["animations"][0]
        for c in anim["channels"]:
            s = anim["samplers"][c["sampler"]]
            canales.append((c["target"]["node"], c["target"]["path"], _accessor(self.d, self.bufs, s["input"])[:, 0],
                            _accessor(self.d, self.bufs, s["output"])))
        return canales

    def duracion(self):
        return max(t[-1] for _, _, t, _ in self.anim)

    def muestrear(self, tiempo):
        """{nodo: {path: valor}} con la animación en `tiempo` (s). Rotaciones por nlerp."""
        out = {}
        for nodo, path, t, v in self.anim:
            i = int(np.clip(np.searchsorted(t, tiempo) - 1, 0, len(t) - 2)) if len(t) > 1 else 0
            if len(t) == 1:
                val = v[0]
            else:
                f = float(np.clip((tiempo - t[i]) / max(t[i + 1] - t[i], 1e-9), 0, 1))
                a, b = v[i], v[i + 1]
                if path == "rotation":
                    b = -b if a @ b < 0 else b
                    val = a * (1 - f) + b * f
                    val = val / np.linalg.norm(val)
                else:
                    val = a * (1 - f) + b * f
            out.setdefault(nodo, {})[path] = val.tolist()
        return out

    def transferir(self, otro, tiempo):
        """La animación de `otro` (mismo rig) en este cuerpo: rotaciones y, en la cadera, la traslación a escala."""
        origen = otro.muestrear(tiempo)
        nombres = {i: clave(n.get("name", "")) for i, n in enumerate(otro.d["nodes"])}
        out = {}
        for nodo, vals in origen.items():
            k = nombres[nodo]
            if k not in self.indice or k == "rootJoint":
                continue
            i = self.indice[k]
            if "rotation" in vals:
                out.setdefault(i, {})["rotation"] = vals["rotation"]
            if k in ("hip", "root") and "translation" in vals:
                razon = self.cfg["alto"] / otro.cfg["alto"]
                out.setdefault(i, {})["translation"] = [v * razon for v in vals["translation"]]
        return out

    def globales(self, anim):
        """Matrices globales de todos los nodos con la animación `anim` encima del reposo."""
        out = {}

        def rec(i, padre):
            n = dict(self.d["nodes"][i])
            if i in anim:
                n.pop("matrix", None)
                n.update(anim[i])
            out[i] = padre @ _matriz_nodo(n)
            for h in self.hijos[i]:
                rec(h, out[i])

        for r in self.d["scenes"][self.d.get("scene", 0)]["nodes"]:
            rec(r, np.eye(4))
        return out

    def _piel(self, m_huesos):
        """Piel lineal: posiciones con las matrices de hueso (J, 4, 4) ya multiplicadas por la inversa de reposo."""
        m = (m_huesos[self.j] * self.w[..., None, None]).sum(1)
        return (m[:, :3, :3] @ self.pos[..., None])[..., 0] + m[:, :3, 3]


class Pose:
    """Esqueleto en el marco de la persona (cm), con operaciones en ejes del mundo."""

    def __init__(self, cuerpo, anim=None):
        self.c = cuerpo
        self.g = {i: cuerpo.marco @ m for i, m in cuerpo.globales(anim or {}).items()}

    def i(self, nombre):
        return self.c.indice[nombre]

    def p(self, nombre):
        return self.g[self.i(nombre)][:3, 3].copy()

    def rotar(self, nombre, r):
        """Gira el hueso y todo lo que cuelga de él alrededor de su articulación."""
        centro = self.p(nombre)
        m = np.eye(4)
        m[:3, :3] = r
        m[:3, 3] = centro - r @ centro
        pila = [self.i(nombre)]
        while pila:
            k = pila.pop()
            self.g[k] = m @ self.g[k]
            pila += self.c.hijos[k]

    def girar(self, nombre, eje, grados):
        self.rotar(nombre, rotacion(EJES[eje], grados))

    def mover(self, nombre, delta):
        m = np.eye(4)
        m[:3, 3] = delta
        pila = [self.i(nombre)]
        while pila:
            k = pila.pop()
            self.g[k] = m @ self.g[k]
            pila += self.c.hijos[k]

    def apuntar(self, a, b, direccion):
        self.rotar(a, rotacion_minima(self.p(b) - self.p(a), direccion))

    def ik(self, a, b, c, objetivo, polo):
        """Dos huesos: lleva c a `objetivo` (hasta donde alcance) con b doblado hacia la dirección `polo`."""
        pa, pb, pc = self.p(a), self.p(b), self.p(c)
        la, lb = np.linalg.norm(pb - pa), np.linalg.norm(pc - pb)
        t = np.asarray(objetivo, float) - pa
        d = float(np.clip(np.linalg.norm(t), abs(la - lb) + 1.0, la + lb - 0.2))
        u = t / np.linalg.norm(t)
        w = np.asarray(polo, float) - (np.asarray(polo, float) @ u) * u
        w /= np.linalg.norm(w)
        x = (la * la - lb * lb + d * d) / (2 * d)
        medio = pa + u * x + w * math.sqrt(max(la * la - x * x, 0.0))
        self.apuntar(a, b, medio - pa)
        self.apuntar(b, c, pa + u * d - self.p(b))

    def pie_plano(self, lado, direccion=(1.0, 0.0, -0.35)):
        self.apuntar(f"foot_{lado}", f"ball_{lado}", direccion)

    def torso(self, adelante=0.0, lado=0.0):
        """Inclina la columna (grados) y deja la cabeza más o menos derecha."""
        for hueso, parte in (("spine_01", 0.5), ("spine_02", 0.3), ("spine_03", 0.2)):
            self.girar(hueso, "y", adelante * parte)
            self.girar(hueso, "x", lado * parte)
        self.girar("neck", "y", -adelante * 0.7)
        self.girar("neck", "x", -lado * 0.7)

    def cadera_en(self, x, y, z):
        self.mover("hip", np.array([x, y, z], float) - self.p("hip"))

    def largo_pierna(self):
        return (np.linalg.norm(self.p("lowerleg_l") - self.p("upperleg_l"))
                + np.linalg.norm(self.p("foot_l") - self.p("lowerleg_l")))

    def malla(self):
        c = self.c
        m = np.stack([self.g[j] @ b for j, b in zip(c.huesos, c.ibm)])
        pos = c._piel(m)
        s = (m[c.j] * c.w[..., None, None]).sum(1)[:, :3, :3]
        nrm = (s @ c.nrm[..., None])[..., 0]
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
        return pos, nrm


# --- poses con moto y de espera -----------------------------------------------------------------
def brazos_abajo(p):
    for lado, s in (("l", 1), ("r", -1)):
        p.apuntar(f"upperarm_{lado}", f"lowerarm_{lado}", (0.05, s * 0.2, -1))
        p.apuntar(f"lowerarm_{lado}", f"hand_{lado}", (0.3, s * 0.1, -1))


def manos_al_manubrio(p, izquierda=True, derecha=True):
    x, y, z = MANUBRIO
    if izquierda:
        p.ik("upperarm_l", "lowerarm_l", "hand_l", (x - 7, y, z + 2), (-0.2, 0.8, -1))
    if derecha:
        p.ik("upperarm_r", "lowerarm_r", "hand_r", (x - 7, -y, z + 2), (-0.2, -0.8, -1))


def montado(c):
    """Sentado en la moto: pies en los posapiés, manos en los puños."""
    p = Pose(c)
    p.cadera_en(0, 0, ALTURA_CADERA)
    p.torso(adelante=14)
    x, y, z = POSAPIES
    for lado, s in (("l", 1), ("r", -1)):
        p.ik(f"upperleg_{lado}", f"lowerleg_{lado}", f"foot_{lado}", (x, s * y, z), (1, s * 0.25, 0.3))
        p.pie_plano(lado)
    manos_al_manubrio(p)
    return p


def horcajadas(c):
    """De pie con la moto entre las piernas (acaba de llegar o va a salir)."""
    p = Pose(c)
    largo = p.largo_pierna()
    z = 8 + math.sqrt(largo ** 2 - 22 ** 2) * 0.985
    p.cadera_en(0, 0, z)
    p.torso(adelante=12)
    for lado, s in (("l", 1), ("r", -1)):
        p.ik(f"upperleg_{lado}", f"lowerleg_{lado}", f"foot_{lado}", (4, s * 30, 8), (1, s * 0.3, 0.2))
        p.pie_plano(lado, (1, s * 0.25, -0.35))
    manos_al_manubrio(p)
    return p


def bajandose(c):
    """Pasando la pierna derecha por encima del asiento, de pie sobre la izquierda al lado izquierdo de la moto."""
    p = Pose(c)
    largo = p.largo_pierna()
    y_cadera = 26
    z = 8 + math.sqrt(largo ** 2 - 16 ** 2) * 0.99
    p.cadera_en(-4, y_cadera, z)
    p.girar("hip", "z", 18)
    p.torso(adelante=24, lado=-6)
    p.ik("upperleg_l", "lowerleg_l", "foot_l", (0, 44, 8), (1, 0.2, 0.2))
    p.pie_plano("l", (1, 0.15, -0.35))
    # La pierna derecha cruza por detrás, alta, con la rodilla doblada sobre el asiento.
    p.ik("upperleg_r", "lowerleg_r", "foot_r", (-34, -12, ASIENTO_Z + 20), (0.5, -0.6, 1))
    p.pie_plano("r", (0.3, -0.8, -0.4))
    manos_al_manubrio(p)
    return p


def empujando(c, otro, fase):
    """Caminando al lado izquierdo de la moto: mano izquierda en el puño, derecha en el asiento (moto a su derecha)."""
    p = Pose(c, _anim_caminata(c, otro, fase))
    p.mover("hip", -np.array([*p.p("hip")[:2], 0.0]))
    p.torso(adelante=10, lado=-4)
    p.ik("upperarm_l", "lowerarm_l", "hand_l", (34, -12, 96), (-0.2, 0.8, -1))
    p.ik("upperarm_r", "lowerarm_r", "hand_r", (-2, -32, 86), (-0.4, -0.7, -1))
    return p


def sentado_de_lado(c):
    """Sentado de lado en el asiento con los pies en el piso (conversando o esperando)."""
    p = Pose(c)
    p.cadera_en(0, 0, ALTURA_CADERA - 2)
    p.torso(adelante=4)
    for lado, s in (("l", 1), ("r", -1)):
        p.ik(f"upperleg_{lado}", f"lowerleg_{lado}", f"foot_{lado}", (44, s * 13, 8), (1, s * 0.15, 0.5))
        p.pie_plano(lado, (1, s * 0.1, -0.35))
    p.ik("upperarm_l", "lowerarm_l", "hand_l", (26, 13, 66), (-0.5, 0.7, -1))
    p.ik("upperarm_r", "lowerarm_r", "hand_r", (26, -13, 66), (-0.5, -0.7, -1))
    return p


def celular(c, otro):
    """De pie mirando el celular: la espera de Sophia con la mano derecha frente al pecho y la cabeza baja."""
    p = Pose(c, _anim_espera(c, otro, ESPERAS[0]))
    h = p.p("hip")
    objetivo = np.array([h[0] + 26, h[1] - 8, h[2] + 34])
    p.ik("upperarm_r", "lowerarm_r", "hand_r", objetivo, (-0.3, -0.8, -1))
    p.girar("neck", "y", 18)
    return p


def _anim_caminata(c, nathan, fase):
    t = (fase / FASES_CAMINATA) * nathan.duracion()
    return nathan.muestrear(t) if c is nathan else c.transferir(nathan, t)


def _anim_espera(c, sophia, tiempo):
    return sophia.muestrear(tiempo) if c is sophia else c.transferir(sophia, tiempo)


# --- salida -------------------------------------------------------------------------------------
def esfera(centro, radios, n=14, m=10):
    """Elipsoide para el casco: (pos, nrm, uv, idx)."""
    th, ph = np.meshgrid(np.linspace(0, 2 * np.pi, n, endpoint=False), np.linspace(0, np.pi, m + 1))
    u = np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], -1).reshape(-1, 3)
    pos = u * radios + centro
    nrm = u / np.array(radios)
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    idx = []
    for j in range(m):
        for i in range(n):
            a, b = j * n + i, j * n + (i + 1) % n
            c, d = a + n, b + n
            idx += [(a, c, b), (b, c, d)]
    return pos, nrm, np.zeros((len(pos), 2)), np.array(idx, np.int64)


def casco(pose):
    """Casco sobre la cabeza, a media altura entre la base del cráneo y la coronilla (huesos head y head_end)."""
    base, punta = pose.p("head"), pose.p("head_end")
    return esfera(base + 0.55 * (punta - base), (13.5, 12.0, 13.0))


def baja_poligonos(pos, nrm, uv, idx, maximo):
    """Reduce un escaneo muy denso quitando triángulos pequeños de forma regular: agrupa por rejilla (pos + uv)."""
    if len(idx) <= maximo:
        return pos, nrm, uv, idx
    rejilla = (np.ptp(pos, axis=0).max()) * math.sqrt(1.0 / maximo) * 1.3
    claves = np.c_[np.floor(pos / rejilla), np.floor(uv * 256)].astype(np.int64)
    _, inv = np.unique(claves, axis=0, return_inverse=True)
    inv = inv.ravel()
    n = inv.max() + 1
    cuenta = np.bincount(inv, minlength=n)[:, None]

    def media(a):
        return np.stack([np.bincount(inv, weights=a[:, k], minlength=n) for k in range(a.shape[1])], 1) / cuenta

    t = inv[idx]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    return media(pos), media(nrm), media(uv), t


def estatico(nombre, cfg):
    """Modelo sin esqueleto: orientado (frente +X), centrado por la cadera, a su altura y apoyado en Z = 0."""
    gltf = FUENTES / cfg["carpeta"] / "scene.gltf"
    trozos, d = cargar_trozos(gltf)
    pos = np.vstack([t[0] for lista in trozos.values() for t in lista])
    arriba = np.array([0.0, 1.0, 0.0])
    frente = np.array(cfg["adelante"], float)
    izq = np.cross(arriba, frente)
    r = np.stack([frente, izq, arriba])
    q = pos @ r.T
    esc = cfg["alto"] / np.ptp(q[:, 2])
    z0 = q[:, 2].min()
    medio = (q[:, 2] > z0 + 0.45 * np.ptp(q[:, 2])) & (q[:, 2] < z0 + 0.6 * np.ptp(q[:, 2]))
    cx, cy = np.median(q[medio, 0]), np.median(q[medio, 1])
    salida = {}
    for mat, lista in trozos.items():
        nuevas = []
        for p, n, uv, idx in lista:
            pp = (p @ r.T - (cx, cy, z0)) * esc
            nn = n @ r.T if n is not None else np.tile((0.0, 0.0, 1.0), (len(pp), 1))
            nuevas.append((pp, nn, uv, idx))
        salida[mat] = nuevas
    # El escaneo de Ryan trae 280 000 triángulos en tres mallas: de lejos bastan unos 40 000.
    for mat, lista in salida.items():
        partes = np.cumsum([0] + [len(t[0]) for t in lista])
        pp = np.vstack([t[0] for t in lista])
        nn = np.vstack([t[1] for t in lista])
        uu = np.vstack([t[2] for t in lista])
        ii = np.vstack([t[3] + b for t, b in zip(lista, partes)])
        salida[mat] = [baja_poligonos(pp, nn, uu, ii, 40000)]
    return salida, describir_materiales(d)


def poses_de(c, nathan, sophia):
    """{nombre: (Pose, actividad, casco)} de un cuerpo con esqueleto."""
    out = {}
    for f in range(FASES_CAMINATA):
        out[f"caminando_{f + 1}"] = (Pose(c, _anim_caminata(c, nathan, f)), "caminando", False)
    for k, t in enumerate(ESPERAS):
        out[f"de_pie_{k + 1}"] = (Pose(c, _anim_espera(c, sophia, t)), "de_pie", False)
    out["celular"] = (celular(c, sophia), "de_pie", False)
    out["montado"] = (montado(c), "montado", True)
    out["horcajadas"] = (horcajadas(c), "horcajadas", True)
    out["bajandose"] = (bajandose(c), "bajandose", True)
    out["empujando"] = (empujando(c, nathan, 1), "empujando", False)
    out["sentado_lado"] = (sentado_de_lado(c), "sentado_lado", False)
    return out


APOYADAS = {"caminando", "de_pie", "empujando"}    # se apoyan en el piso por su punto más bajo


def hornear(nombre, c, pose, actividad, con_casco):
    """Escribe el OBJ de una pose. Devuelve sus datos."""
    pos, nrm = pose.malla()
    if actividad in APOYADAS:
        pos = pos - (0, 0, pos[:, 2].min())
    h = pose.p("hip")
    if actividad in ("caminando", "de_pie"):
        pos = pos - (h[0], h[1], 0)
    trozos = {"0": [(pos, nrm, c.uv, c.idx)]}
    if con_casco:
        trozos["casco"] = [casco(pose)]
    obj = SALIDA / nombre / "modelo.obj"
    obj.parent.mkdir(parents=True, exist_ok=True)
    tri = escribir_obj(trozos, obj, c.cfg["carpeta"])
    return dict(cuerpo=c.nombre, actividad=actividad, casco=con_casco, triangulos=tri,
                caja=[pos.min(0).round(1).tolist(), pos.max(0).round(1).tolist()])


def hoja_control(ruta, datos):
    """Hoja con cada pose de lado y desde arriba (colores de la textura), con el asiento y el manubrio nominales."""
    texturas = {}
    celdas = []
    for nombre, info in datos.items():
        trozos = _leer_obj_simple(SALIDA / nombre / "modelo.obj")
        pos, uv, idx = trozos
        carpeta = (CUERPOS.get(info["cuerpo"]) or ESTATICOS[info["cuerpo"]])["carpeta"]
        if carpeta not in texturas:
            mat = next(p for p in sorted((FUENTES / carpeta / "textures").iterdir()) if "emissive" not in p.name)
            texturas[carpeta] = cv2.resize(cv2.imread(str(mat)), (1024, 1024), interpolation=cv2.INTER_AREA)
        celdas.append(_celda(nombre, pos, uv, idx, texturas[carpeta]))
    por_fila = 6
    filas = [np.hstack(celdas[i:i + por_fila] + [np.full_like(celdas[0], 255)] * (por_fila - len(celdas[i:i + por_fila])))
             for i in range(0, len(celdas), por_fila)]
    cv2.imwrite(str(ruta), np.vstack(filas))


def _leer_obj_simple(obj):
    v, vt, caras = [], [], []
    for linea in open(obj, encoding="utf-8"):
        if linea.startswith("v "):
            v.append([float(x) for x in linea.split()[1:]])
        elif linea.startswith("vt "):
            vt.append([float(x) for x in linea.split()[1:]])
        elif linea.startswith("f "):
            caras.append([tuple(int(k) if k else 0 for k in t.split("/")) for t in linea.split()[1:]])
    v, vt = np.array(v), np.array(vt)
    idx = np.array([[t[0] - 1 for t in f] for f in caras])
    tuv = np.array([[t[1] - 1 for t in f] for f in caras])
    uv = np.zeros((len(v), 2))
    uv[idx.ravel()] = vt[tuv.ravel()]
    return v, uv, idx


def _celda(nombre, pos, uv, idx, tex, alto=300):
    """Dos vistas: de lado (la moto iría de izquierda a derecha, frente a la derecha) y desde arriba."""
    esc = (alto - 30) / 200.0
    img = np.full((alto, 420, 3), 240, np.uint8)
    h, w = tex.shape[:2]

    def vista(ox, oy, a, b, signo_b, orden):
        x = ox + pos[:, a] * esc
        y = oy - pos[:, b] * esc * signo_b
        t = idx[np.argsort(pos[idx, orden].mean(1))]
        if len(t) > 12000:
            t = t[:: len(t) // 12000]
        pts = np.stack([x, y], 1)[t].astype(np.int32)
        u = uv[t].mean(1)
        col = tex[((1 - u[:, 1]) % 1 * (h - 1)).astype(int), (u[:, 0] % 1 * (w - 1)).astype(int)]
        for tri, c in zip(pts, col):
            cv2.fillConvexPoly(img, tri, (int(c[0]), int(c[1]), int(c[2])))

    # Referencias: piso, asiento (rectángulo) y puño.
    cv2.line(img, (0, alto - 12), (210, alto - 12), (120, 120, 120), 1)
    x0 = 90
    cv2.rectangle(img, (int(x0 - 30 * esc), int(alto - 12 - ASIENTO_Z * esc)), (int(x0 + 30 * esc), int(alto - 12 - (ASIENTO_Z - 8) * esc)),
                  (60, 160, 60), 1)
    cv2.circle(img, (int(x0 + MANUBRIO[0] * esc), int(alto - 12 - MANUBRIO[2] * esc)), 4, (60, 160, 60), 1)
    vista(x0, alto - 12, 0, 2, 1, 1)
    vista(310, alto / 2, 0, 1, 1, 2)
    cv2.line(img, (int(310 - 30 * esc), int(alto / 2)), (int(310 + 62 * esc), int(alto / 2)), (60, 160, 60), 1)
    cv2.putText(img, nombre, (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 0, 180), 1, cv2.LINE_AA)
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hoja", help="PNG con todas las poses, para revisarlas")
    args = ap.parse_args()
    SALIDA.mkdir(parents=True, exist_ok=True)
    nathan, sophia = Cuerpo("nathan", CUERPOS["nathan"]), Cuerpo("sophia", CUERPOS["sophia"])
    datos = {}
    for c in (nathan, sophia):
        for pose, (p, actividad, con_casco) in poses_de(c, nathan, sophia).items():
            nombre = f"{c.nombre}_{pose}"
            datos[nombre] = hornear(nombre, c, p, actividad, con_casco)
            print(nombre, datos[nombre]["triangulos"], "tri, caja", datos[nombre]["caja"])
    for nombre, cfg in ESTATICOS.items():
        trozos, _ = estatico(nombre, cfg)
        obj = SALIDA / nombre / "modelo.obj"
        obj.parent.mkdir(parents=True, exist_ok=True)
        tri = escribir_obj(trozos, obj, cfg["carpeta"])
        pos = np.vstack([t[0] for lista in trozos.values() for t in lista])
        datos[nombre] = dict(cuerpo=nombre, actividad=cfg["actividad"], casco=False, triangulos=tri,
                             caja=[pos.min(0).round(1).tolist(), pos.max(0).round(1).tolist()])
        print(nombre, tri, "tri, caja", datos[nombre]["caja"])
    RUTA_DATOS.write_text(json.dumps(datos, indent=1), encoding="utf-8")
    print(f"{len(datos)} mallas en {SALIDA}")
    if args.hoja:
        hoja_control(args.hoja, datos)


if __name__ == "__main__":
    main()
