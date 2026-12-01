# Layout del lote: codigo del apendice A de docs/ESPECIFICACION_PARQUEADERO_UNREAL.md.
# Es la fuente de verdad del layout; las medidas se cambian en las constantes de abajo.
# Desde el 2026-11-11 copia el lote real medido en el video de las camaras 1 y 3 (pipeline/calibrar_reales.py): las
# filas dobles tienen 26 puestos por lado y llegan al borde oeste como las sencillas (antes 24, desde la separadora 2),
# y la pintura es blanca salvo en Doble_5, Doble_6 y Sencillo_S, que es amarilla, y en el lado norte de Doble_3, que es
# blanco hueso (croma de la pintura menos el piso 0,11-0,17 en la camara 1 a las 13:00, frente a 0,0-0,07 en las
# blancas y 0,4-0,9 en las amarillas). Donde los dos lados de una fila doble tienen distinta pintura, sus separadoras
# se parten en el medio del tope.
# Generador de referencia del layout (cm, origen = esquina NO del lote, +X Este, +Y Sur)
W, LW, L, TD, TW = 90, 10, 200, 16, 60          # ancho interior puesto, linea, largo puesto, fondo tope, ancho tope
MX, MY, AISLE = 30, 15, 200                      # margen N/S, margen E/O, pasillo
N_S, N_D, N_DOBLES = 26, 26, 6                   # puestos sencillo, por lado en doble, cantidad de dobles
I0_D = N_S - N_D                                 # primera separadora de los dobles (0: van de borde a borde)
AMARILLAS = ("Doble_5", "Doble_6", "Sencillo_S")  # filas con pintura amarilla; el resto es blanca
CREMA = ("Doble_3_N",)                           # lados de fila con pintura blanco hueso
PITCH = W + LW

def pintura(nombre):
    """'blanca', 'amarilla' o 'crema' para una fila sencilla ('Sencillo_S') o un lado de fila doble ('Doble_3_N')."""
    if nombre in CREMA:
        return "crema"
    modulo = nombre[:-2] if nombre.startswith("Doble_") else nombre
    return "amarilla" if modulo in AMARILLAS else "blanca"

def build_layout():
    ws = L + TD + LW            # 226
    wd = 2*L + TD + 2*LW        # 436
    lote_x = 2*MY + N_S*W + (N_S+1)*LW                         # 2640 (E-O)
    lote_y = 2*MX + 2*ws + N_DOBLES*wd + (N_DOBLES+1)*AISLE    # 4528 (N-S)
    mods, y = [], MX
    mods.append(dict(nombre="Sencillo_N", tipo="S", y0=y, largo=ws)); y += ws
    for k in range(1, N_DOBLES+1):
        mods.append(dict(nombre=f"Pasillo_{k}", tipo="P", y0=y, largo=AISLE)); y += AISLE
        mods.append(dict(nombre=f"Doble_{k}", tipo="D", y0=y, largo=wd)); y += wd
    mods.append(dict(nombre=f"Pasillo_{N_DOBLES+1}", tipo="P", y0=y, largo=AISLE)); y += AISLE
    mods.append(dict(nombre="Sencillo_S", tipo="S", y0=y, largo=ws)); y += ws
    assert y + MX == lote_y

    def xl(i): return MY + PITCH*i      # inicio (X) de la linea separadora i, i=0..26; los dobles usan i=I0_D..26
    slots, lines, topes = [], [], []    # rect = [x0, y0, x1, y1]
    lines_mod, lines_pint = [], []      # modulo y pintura de cada linea
    n = 0
    for m in mods:
        y0 = m["y0"]
        if m["tipo"] == "S":
            norte = m["nombre"] == "Sencillo_N"
            for i in range(N_S+1):      # separadoras (paralelas a Y)
                lines.append([xl(i), y0, xl(i)+LW, y0+ws])
            cy = y0 + (ws-LW) if norte else y0                   # linea de cierre, lado del pasillo
            lines.append([MY, cy, MY+N_S*PITCH+LW, cy+LW])
            lines_pint += [pintura(m["nombre"])] * (len(lines) - len(lines_pint))
            ty = y0 if norte else y0+ws-TD                       # tope al fondo (norte en Sencillo_N, sur en Sencillo_S)
            for i in range(N_S):
                topes.append([xl(i)+LW+(W-TW)/2, ty, xl(i)+LW+(W+TW)/2, ty+TD])
                s0 = y0+TD if norte else y0+LW
                n += 1
                slots.append(dict(id=n, modulo=m["nombre"], i=i, cx=xl(i)+LW+W/2, cy=s0+L/2,
                                  yaw=-90 if norte else 90, rect=[xl(i)+LW, s0, xl(i)+LW+W, s0+L]))
        elif m["tipo"] == "D":
            for lado in ("N", "S"):
                for i in range(N_D):
                    ii = i + I0_D
                    s0 = y0+LW if lado == "N" else y0+LW+L+TD
                    n += 1
                    slots.append(dict(id=n, modulo=f'{m["nombre"]}_{lado}', i=i, cx=xl(ii)+LW+W/2, cy=s0+L/2,
                                      yaw=90 if lado == "N" else -90, rect=[xl(ii)+LW, s0, xl(ii)+LW+W, s0+L]))
            p_n, p_s = pintura(f'{m["nombre"]}_N'), pintura(f'{m["nombre"]}_S')
            y_medio = y0 + LW + L + TD/2
            for ii in range(I0_D, N_D+I0_D+1):
                if p_n == p_s:
                    lines.append([xl(ii), y0, xl(ii)+LW, y0+wd]); lines_pint.append(p_n)
                else:
                    lines.append([xl(ii), y0, xl(ii)+LW, y_medio]); lines_pint.append(p_n)
                    lines.append([xl(ii), y_medio, xl(ii)+LW, y0+wd]); lines_pint.append(p_s)
            x_a, x_b = xl(I0_D), xl(N_D+I0_D)+LW
            lines.append([x_a, y0, x_b, y0+LW]); lines_pint.append(p_n)
            lines.append([x_a, y0+wd-LW, x_b, y0+wd]); lines_pint.append(p_s)
            for i in range(N_D):
                ii = i+I0_D
                topes.append([xl(ii)+LW+(W-TW)/2, y0+LW+L, xl(ii)+LW+(W+TW)/2, y0+LW+L+TD])
        lines_mod += [m["nombre"]] * (len(lines) - len(lines_mod))
    amarillas = [p == "amarilla" for p in lines_pint]
    return dict(lote=(lote_x, lote_y), modulos=mods, puestos=slots, lineas=lines, topes=topes,
                lineas_modulo=lines_mod, lineas_pintura=lines_pint, lineas_amarillas=amarillas)

if __name__ == "__main__":
    d = build_layout()
    print(d["lote"], len(d["puestos"]), len(d["lineas"]), len(d["topes"]))
