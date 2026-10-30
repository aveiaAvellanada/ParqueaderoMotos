# Layout del lote: codigo del apendice A de docs/ESPECIFICACION_PARQUEADERO_UNREAL.md, copiado sin cambios.
# Es la fuente de verdad del layout; las medidas se cambian en las constantes de abajo.
# Generador de referencia del layout (cm, origen = esquina NO del lote, +X Este, +Y Sur)
W, LW, L, TD, TW = 90, 10, 200, 16, 60          # ancho interior puesto, linea, largo puesto, fondo tope, ancho tope
MX, MY, AISLE = 30, 15, 200                      # margen N/S, margen E/O, pasillo
N_S, N_D, N_DOBLES = 26, 24, 6                   # puestos sencillo, por lado en doble, cantidad de dobles
PITCH = W + LW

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

    def xl(i): return MY + PITCH*i      # inicio (X) de la linea separadora i, i=0..26; los dobles usan i=2..26
    slots, lines, topes = [], [], []    # rect = [x0, y0, x1, y1]
    n = 0
    for m in mods:
        y0 = m["y0"]
        if m["tipo"] == "S":
            norte = m["nombre"] == "Sencillo_N"
            for i in range(N_S+1):      # separadoras (paralelas a Y)
                lines.append([xl(i), y0, xl(i)+LW, y0+ws])
            cy = y0 + (ws-LW) if norte else y0                   # linea de cierre, lado del pasillo
            lines.append([MY, cy, MY+N_S*PITCH+LW, cy+LW])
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
                    ii = i + 2
                    s0 = y0+LW if lado == "N" else y0+LW+L+TD
                    n += 1
                    slots.append(dict(id=n, modulo=f'{m["nombre"]}_{lado}', i=i, cx=xl(ii)+LW+W/2, cy=s0+L/2,
                                      yaw=90 if lado == "N" else -90, rect=[xl(ii)+LW, s0, xl(ii)+LW+W, s0+L]))
            for ii in range(2, N_D+2+1):
                lines.append([xl(ii), y0, xl(ii)+LW, y0+wd])
            x_a, x_b = xl(2), xl(N_D+2)+LW
            lines.append([x_a, y0, x_b, y0+LW])
            lines.append([x_a, y0+wd-LW, x_b, y0+wd])
            for i in range(N_D):
                ii = i+2
                topes.append([xl(ii)+LW+(W-TW)/2, y0+LW+L, xl(ii)+LW+(W+TW)/2, y0+LW+L+TD])
    return dict(lote=(lote_x, lote_y), modulos=mods, puestos=slots, lineas=lines, topes=topes)

if __name__ == "__main__":
    d = build_layout()
    print(d["lote"], len(d["puestos"]), len(d["lineas"]), len(d["topes"]))
