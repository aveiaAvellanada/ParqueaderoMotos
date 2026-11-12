"""Genera las figuras pedagógicas de YOLO explicadas con el proyecto ParqueaderoMotos."""
import json
import math
from pathlib import Path
import cv2
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

# Configurar matplotlib
plt.rcParams['font.sans-serif'] = 'DejaVu Sans'
plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['figure.dpi'] = 200

SALIDA_DIR = Path("docs/yolo_explicado_img")
SALIDA_DIR.mkdir(parents=True, exist_ok=True)

# Rutas de imágenes base
IMG_E1_A = Path("dataset/crudo/images/e00001_A.jpg")
LBL_E1_A = Path("dataset/crudo/labels/e00001_A.txt")

def leer_etiquetas(ruta_txt, w_img=1280, h_img=720):
    cajas = []
    if not ruta_txt.exists():
        return cajas
    for line in ruta_txt.read_text(encoding="utf-8").strip().splitlines():
        partes = line.split()
        if len(partes) >= 5:
            cls_id = int(partes[0])
            cx, cy, w, h = map(float, partes[1:5])
            x0 = (cx - w / 2) * w_img
            y0 = (cy - h / 2) * h_img
            x1 = (cx + w / 2) * w_img
            y1 = (cy + h / 2) * h_img
            cajas.append({
                'cls': cls_id, 'cx': cx, 'cy': cy, 'w': w, 'h': h,
                'x0': x0, 'y0': y0, 'x1': x1, 'y1': y1,
                'px_cx': cx * w_img, 'px_cy': cy * h_img,
                'px_w': w * w_img, 'px_h': h * h_img
            })
    return cajas

# -------------------------------------------------------------
# FIGURA 1: Clasificación vs Localización vs Detección
# -------------------------------------------------------------
def generar_figura_1():
    print("Generando Figura 1: Conceptos CV...")
    img = cv2.imread(str(IMG_E1_A))
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    cajas = leer_etiquetas(LBL_E1_A)
    
    # Elegir una moto clara en primer/medio plano
    # La caja 0 en e00001_A es cx=0.198, cy=0.439
    c0 = cajas[0]
    
    # Crop para clasificación y localización
    pad = 40
    crop_x0 = max(0, int(c0['x0'] - pad))
    crop_y0 = max(0, int(c0['y0'] - pad))
    crop_x1 = min(1280, int(c0['x1'] + pad))
    crop_y1 = min(720, int(c0['y1'] + pad))
    crop = img_rgb[crop_y0:crop_y1, crop_x0:crop_x1]
    
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    
    # 1. Clasificación
    axes[0].imshow(crop)
    axes[0].set_title("(1) Clasificación\n¿Qué objeto hay en la imagen?", fontsize=13, fontweight='bold', color='#1e293b', pad=10)
    axes[0].text(0.5, -0.15, 'Salida: Categoría única ("moto")\nSin información espacial/coordenadas', 
                 ha='center', va='top', transform=axes[0].transAxes, fontsize=10, 
                 bbox=dict(boxstyle='round,pad=0.5', facecolor='#f1f5f9', edgecolor='#94a3b8'))
    axes[0].axis('off')
    
    # 2. Localización
    axes[1].imshow(crop)
    # Dibujar bounding box relativo al crop
    bx0 = c0['x0'] - crop_x0
    by0 = c0['y0'] - crop_y0
    bw = c0['px_w']
    bh = c0['px_h']
    rect = patches.Rectangle((bx0, by0), bw, bh, linewidth=2.5, edgecolor='#ec4899', facecolor='none')
    axes[1].add_patch(rect)
    axes[1].plot(bx0 + bw/2, by0 + bh/2, 'ro', markersize=6)
    axes[1].text(bx0, by0 - 5, 'moto 0.99', color='white', fontsize=9, fontweight='bold',
                 bbox=dict(boxstyle='square,pad=0.2', facecolor='#ec4899', edgecolor='none'))
    axes[1].set_title("(2) Localización\n¿Dónde está el objeto principal?", fontsize=13, fontweight='bold', color='#1e293b', pad=10)
    axes[1].text(0.5, -0.15, 'Salida: 1 Categoría + 1 Bounding Box\n[bx, by, bw, bh] del objeto individual', 
                 ha='center', va='top', transform=axes[1].transAxes, fontsize=10,
                 bbox=dict(boxstyle='round,pad=0.5', facecolor='#fdf2f8', edgecolor='#f472b6'))
    axes[1].axis('off')
    
    # 3. Detección (YOLO en ParqueaderoMotos)
    img_det = img_rgb.copy()
    for c in cajas[:20]: # dibujar las primeras 20
        cv2.rectangle(img_det, (int(c['x0']), int(c['y0'])), (int(c['x1']), int(c['y1'])), (34, 197, 94), 2)
    axes[2].imshow(img_det)
    axes[2].set_title("(3) Detección de Objetos (YOLO)\n¿Cuántos objetos hay y dónde están todos?", fontsize=13, fontweight='bold', color='#1e293b', pad=10)
    axes[2].text(0.5, -0.15, 'Salida: Múltiples Bounding Boxes simultáneos\nDecenas de motos en una sola pasada de red', 
                 ha='center', va='top', transform=axes[2].transAxes, fontsize=10,
                 bbox=dict(boxstyle='round,pad=0.5', facecolor='#f0fdf4', edgecolor='#86efac'))
    axes[2].axis('off')
    
    plt.tight_layout()
    plt.savefig(SALIDA_DIR / "fig1_conceptos.png", bbox_inches='tight', dpi=200)
    plt.close()

# -------------------------------------------------------------
# FIGURA 2: Vector de Predicción Bounding Box
# -------------------------------------------------------------
def generar_figura_2():
    print("Generando Figura 2: Vector Bounding Box...")
    img = cv2.imread(str(IMG_E1_A))
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    cajas = leer_etiquetas(LBL_E1_A)
    c0 = cajas[0] # cx=0.198149, cy=0.439031, w=0.085164, h=0.097124
    
    fig = plt.figure(figsize=(14, 6))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.2, 0.8])
    
    ax0 = fig.add_subplot(gs[0])
    ax0.imshow(img_rgb)
    
    # Ejes normalizados en la imagen
    ax0.set_xlim(-50, 1330)
    ax0.set_ylim(770, -50)
    
    # Dibujar marco de referencia (0,0) a (1,1)
    ax0.plot([0, 1280, 1280, 0, 0], [0, 0, 720, 720, 0], color='#64748b', linestyle='--', linewidth=1.5)
    ax0.text(10, 30, 'Origen (0, 0)', color='#ef4444', fontsize=10, fontweight='bold', bbox=dict(facecolor='white', alpha=0.8, pad=2))
    ax0.text(1130, 700, 'Extremo (1, 1)', color='#ef4444', fontsize=10, fontweight='bold', bbox=dict(facecolor='white', alpha=0.8, pad=2))
    
    # Resaltar la moto seleccionada
    x0, y0, x1, y1 = c0['x0'], c0['y0'], c0['x1'], c0['y1']
    rect = patches.Rectangle((x0, y0), c0['px_w'], c0['px_h'], linewidth=2.5, edgecolor='#06b6d4', facecolor='none')
    ax0.add_patch(rect)
    
    # Líneas guía hacia los ejes
    cx_px, cy_px = c0['px_cx'], c0['px_cy']
    ax0.plot([cx_px, cx_px], [0, cy_px], color='#f59e0b', linestyle=':', linewidth=1.5)
    ax0.plot([0, cx_px], [cy_px, cy_px], color='#f59e0b', linestyle=':', linewidth=1.5)
    ax0.plot(cx_px, cy_px, 'ro', markersize=8)
    
    ax0.text(cx_px + 15, cy_px - 10, f'Centro (bx, by)\n({c0["cx"]:.3f}, {c0["cy"]:.3f})', 
             color='#0f172a', fontsize=9, fontweight='bold', bbox=dict(facecolor='#fef3c7', edgecolor='#f59e0b', pad=3))
    
    # Cotas de ancho y alto
    ax0.annotate('', xy=(x0, y0 - 15), xytext=(x1, y0 - 15),
                 arrowprops=dict(arrowstyle='<->', color='#06b6d4', lw=2))
    ax0.text((x0 + x1)/2, y0 - 25, f'bw = {c0["w"]:.3f} (109 px)', color='#0891b2', fontsize=9, fontweight='bold', ha='center')
    
    ax0.annotate('', xy=(x1 + 15, y0), xytext=(x1 + 15, y1),
                 arrowprops=dict(arrowstyle='<->', color='#06b6d4', lw=2))
    ax0.text(x1 + 25, (y0 + y1)/2, f'bh = {c0["h"]:.3f}\n(70 px)', color='#0891b2', fontsize=9, fontweight='bold', va='center')
    
    ax0.set_title("Sistema de Coordenadas Normalizadas (Cámara A)", fontsize=12, fontweight='bold')
    ax0.axis('off')
    
    # Panel de vectores de predicción
    ax1 = fig.add_subplot(gs[1])
    ax1.axis('off')
    
    texto_vector = (
        "VECTOR DE PREDICCIÓN (YOLO)\n\n"
        "y = [ p_c,  b_x,  b_y,  b_w,  b_h,  c_0 ]^T\n\n"
        "y_moto = [\n"
        "   1.000,   # p_c : Probabilidad de objeto\n"
        "   0.198,   # b_x : Centro X normalizado (0 a 1)\n"
        "   0.439,   # b_y : Centro Y normalizado (0 a 1)\n"
        "   0.085,   # b_w : Ancho normalizado (0 a 1)\n"
        "   0.097,   # b_h : Alto normalizado (0 a 1)\n"
        "   1.000    # c_0 : Clase 0 ('moto')\n"
        "]\n\n"
        "Conversión a Píxeles Reales (1280 x 720):\n"
        f"• X_centro = b_x * 1280 = 0.198 * 1280 = 253.6 px\n"
        f"• Y_centro = b_y * 720  = 0.439 * 720  = 316.1 px\n"
        f"• Ancho    = b_w * 1280 = 0.085 * 1280 = 109.0 px\n"
        f"• Alto     = b_h * 720  = 0.097 * 720  =  69.9 px\n\n"
        "¿Qué pasa en una celda de asfalto vacío?\n"
        "y_vacio = [ 0.000,  ?,  ?,  ?,  ?,  ? ]^T\n"
        "Si p_c < 0.25, las coordenadas y clases se ignoran."
    )
    
    ax1.text(0.05, 0.95, texto_vector, transform=ax1.transAxes, fontsize=10.5, va='top', ha='left',
             bbox=dict(boxstyle='round,pad=0.8', facecolor='#f8fafc', edgecolor='#cbd5e1', linewidth=1.5))
    
    plt.tight_layout()
    plt.savefig(SALIDA_DIR / "fig2_vector_caja.png", bbox_inches='tight', dpi=200)
    plt.close()

# -------------------------------------------------------------
# FIGURA 3: Intersección sobre Unión (IoU)
# -------------------------------------------------------------
def generar_figura_3():
    print("Generando Figura 3: IoU...")
    img = cv2.imread(str(IMG_E1_A))
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    cajas = leer_etiquetas(LBL_E1_A)
    c0 = cajas[0]
    
    # Recorte alrededor de la moto
    pad_x, pad_y = 60, 50
    crop_x0 = max(0, int(c0['x0'] - pad_x))
    crop_y0 = max(0, int(c0['y0'] - pad_y))
    crop_x1 = min(1280, int(c0['x1'] + pad_x))
    crop_y1 = min(720, int(c0['y1'] + pad_y))
    crop = img_rgb[crop_y0:crop_y1, crop_x0:crop_x1]
    
    # Cajas relativas al crop
    gt_x0 = c0['x0'] - crop_x0
    gt_y0 = c0['y0'] - crop_y0
    gt_w = c0['px_w']
    gt_h = c0['px_h']
    
    # Simular una predicción con ligero desplazamiento (IoU ~ 0.82)
    pr_x0 = gt_x0 + 7
    pr_y0 = gt_y0 - 5
    pr_w = gt_w * 0.98
    pr_h = gt_h * 1.04
    
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    
    # 1. Visualización sobre imagen real
    axes[0].imshow(crop)
    # Ground truth (fucsia/verde)
    rect_gt = patches.Rectangle((gt_x0, gt_y0), gt_w, gt_h, linewidth=2.5, edgecolor='#22c55e', facecolor='none', label='Ground Truth (Ideal)')
    # Predicción (amarillo/naranja)
    rect_pr = patches.Rectangle((pr_x0, pr_y0), pr_w, pr_h, linewidth=2.5, edgecolor='#f59e0b', facecolor='none', label='Predicción YOLO')
    axes[0].add_patch(rect_gt)
    axes[0].add_patch(rect_pr)
    
    # Zona de intersección sombreada
    ix0 = max(gt_x0, pr_x0)
    iy0 = max(gt_y0, pr_y0)
    ix1 = min(gt_x0 + gt_w, pr_x0 + pr_w)
    iy1 = min(gt_y0 + gt_h, pr_y0 + pr_h)
    rect_int = patches.Rectangle((ix0, iy0), ix1 - ix0, iy1 - iy0, facecolor='#06b6d4', alpha=0.45, hatch='//', label='Intersección')
    axes[0].add_patch(rect_int)
    
    axes[0].legend(loc='upper right', fontsize=9, framealpha=0.9)
    axes[0].set_title("Superposición en una Moto del Parqueadero", fontsize=11, fontweight='bold')
    axes[0].axis('off')
    
    # 2. Esquema geométrico Intersección vs Unión
    axes[1].set_xlim(0, 100)
    axes[1].set_ylim(0, 100)
    axes[1].axis('off')
    
    # Caja A (Ideal)
    box_a = patches.Rectangle((15, 25), 45, 55, facecolor='#dcfce7', edgecolor='#22c55e', linewidth=2, label='A: Ground Truth')
    # Caja B (Predicción)
    box_b = patches.Rectangle((28, 20), 48, 55, facecolor='#fef3c7', edgecolor='#f59e0b', linewidth=2, alpha=0.7, label='B: Predicción')
    # Intersección
    box_i = patches.Rectangle((28, 25), 32, 50, facecolor='#06b6d4', edgecolor='#0891b2', linewidth=1.5, hatch='//', alpha=0.6, label='Intersección (A ∩ B)')
    
    axes[1].add_patch(box_a)
    axes[1].add_patch(box_b)
    axes[1].add_patch(box_i)
    axes[1].legend(loc='lower center', bbox_to_anchor=(0.5, -0.05), ncol=2, fontsize=8.5)
    axes[1].set_title("Geometría de Áreas: Intersección y Unión", fontsize=11, fontweight='bold')
    
    # 3. Fórmulas y métricas del proyecto
    axes[2].axis('off')
    texto_iou = (
        "FÓRMULA MATEMÁTICA:\n\n"
        "           Área(A ∩ B)     Área Intersección\n"
        "  IoU  =  ───────────── = ─────────────────\n"
        "           Área(A ∪ B)        Área Unión\n\n"
        "Interpretación Numérica:\n"
        "• IoU = 0.00  -> Cajas disjuntas (peor caso)\n"
        "• IoU = 0.84  -> Caso real ParqueaderoMotos\n"
        "• IoU = 1.00  -> Superposición perfecta\n\n"
        "Métricas Reales de Nuestro Modelo ('final'):\n"
        "• mAP50    = 0.987  (IoU >= 0.50)\n"
        "• mAP50-95 = 0.843  (promedio estricto de\n"
        "  IoU desde 0.50 hasta 0.95 con paso 0.05)"
    )
    axes[2].text(0.05, 0.95, texto_iou, transform=axes[2].transAxes, fontsize=10, va='top',
                 bbox=dict(boxstyle='round,pad=0.6', facecolor='#f8fafc', edgecolor='#cbd5e1'))
    
    plt.tight_layout()
    plt.savefig(SALIDA_DIR / "fig3_iou.png", bbox_inches='tight', dpi=200)
    plt.close()

# -------------------------------------------------------------
# FIGURA 4: Supresión de No Máximos (NMS)
# -------------------------------------------------------------
def generar_figura_4():
    print("Generando Figura 4: NMS...")
    img = cv2.imread(str(IMG_E1_A))
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    cajas = leer_etiquetas(LBL_E1_A)
    c0 = cajas[0]
    
    pad_x, pad_y = 70, 60
    crop_x0 = max(0, int(c0['x0'] - pad_x))
    crop_y0 = max(0, int(c0['y0'] - pad_y))
    crop_x1 = min(1280, int(c0['x1'] + pad_x))
    crop_y1 = min(720, int(c0['y1'] + pad_y))
    crop = img_rgb[crop_y0:crop_y1, crop_x0:crop_x1]
    
    gx = c0['x0'] - crop_x0
    gy = c0['y0'] - crop_y0
    gw = c0['px_w']
    gh = c0['px_h']
    
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    
    # 1. Predicciones Múltiples Crudas
    axes[0].imshow(crop)
    candidatas = [
        (gx + 2, gy - 2, gw * 1.01, gh * 0.99, 0.94, '#22c55e'), # mejor
        (gx - 6, gy + 4, gw * 0.95, gh * 1.05, 0.81, '#f59e0b'), # redundante
        (gx + 12, gy + 8, gw * 1.08, gh * 0.92, 0.73, '#f59e0b'), # redundante
        (gx + 20, gy - 15, gw * 0.8, gh * 0.8, 0.28, '#ef4444'), # baja conf
    ]
    for x, y, w, h, conf, col in candidatas:
        rect = patches.Rectangle((x, y), w, h, linewidth=2, edgecolor=col, facecolor='none')
        axes[0].add_patch(rect)
        axes[0].text(x, y - 4, f'moto {conf:.2f}', color='white', fontsize=8, fontweight='bold',
                     bbox=dict(facecolor=col, edgecolor='none', pad=1))
    axes[0].set_title("(1) Predicciones Crudas\nMúltiples cajas de celdas vecinas", fontsize=11, fontweight='bold')
    axes[0].axis('off')
    
    # 2. Paso de Supresión
    axes[1].imshow(crop)
    # Mejor confirmada
    x_top, y_top, w_top, h_top, conf_top, col_top = candidatas[0]
    rect_top = patches.Rectangle((x_top, y_top), w_top, h_top, linewidth=2.5, edgecolor='#22c55e', facecolor='none')
    axes[1].add_patch(rect_top)
    axes[1].text(x_top, y_top - 4, f'MÁXIMO: {conf_top:.2f}', color='white', fontsize=8.5, fontweight='bold',
                 bbox=dict(facecolor='#22c55e', edgecolor='none', pad=1))
    
    # Cajas suprimidas con tachadura
    for x, y, w, h, conf, col in candidatas[1:]:
        rect = patches.Rectangle((x, y), w, h, linewidth=1.5, edgecolor='#94a3b8', facecolor='none', linestyle='--')
        axes[1].add_patch(rect)
        axes[1].plot([x, x + w], [y, y + h], color='#ef4444', linewidth=2)
        axes[1].plot([x, x + w], [y + h, y], color='#ef4444', linewidth=2)
        motivo = "IoU>0.70" if conf > 0.5 else "Conf<0.25"
        axes[1].text(x + w/2, y + h/2, f'Suprimido\n({motivo})', color='#ef4444', fontsize=7.5, fontweight='bold', ha='center',
                     bbox=dict(facecolor='white', alpha=0.85, pad=1))
        
    axes[1].set_title("(2) Supresión por Confianza e IoU\nUmbral IoU=0.70 (args.yaml)", fontsize=11, fontweight='bold')
    axes[1].axis('off')
    
    # 3. Resultado Final
    axes[2].imshow(crop)
    rect_fin = patches.Rectangle((x_top, y_top), w_top, h_top, linewidth=2.5, edgecolor='#22c55e', facecolor='none')
    axes[2].add_patch(rect_fin)
    axes[2].plot(x_top + w_top/2, y_top + h_top/2, 'ro', markersize=6)
    axes[2].text(x_top, y_top - 4, f'moto 0.94', color='white', fontsize=8.5, fontweight='bold',
                 bbox=dict(facecolor='#22c55e', edgecolor='none', pad=1))
    axes[2].set_title("(3) Detección Final Limpia\nExactamente 1 Bounding Box por moto", fontsize=11, fontweight='bold')
    axes[2].axis('off')
    
    plt.tight_layout()
    plt.savefig(SALIDA_DIR / "fig4_nms.png", bbox_inches='tight', dpi=200)
    plt.close()

# -------------------------------------------------------------
# FIGURA 5: LA GRILLA S x S EN PARQUEADEROMOTOS (Petición clave)
# -------------------------------------------------------------
def generar_figura_5():
    print("Generando Figura 5: Grilla S x S en ParqueaderoMotos...")
    img = cv2.imread(str(IMG_E1_A))
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    cajas = leer_etiquetas(LBL_E1_A)
    
    # Definir grilla conceptual 16 x 9 celdas sobre imagen 1280 x 720
    # Cada celda mide 80 x 80 px exactamente
    gx_num = 16
    gy_num = 9
    cell_w = 1280 / gx_num # 80 px
    cell_h = 720 / gy_num  # 80 px
    
    fig = plt.figure(figsize=(15, 8.5))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.3, 0.7], height_ratios=[1, 1])
    
    ax_main = fig.add_subplot(gs[:, 0])
    ax_main.imshow(img_rgb)
    
    # Dibujar líneas de la grilla
    for i in range(gx_num + 1):
        x = i * cell_w
        ax_main.axvline(x, color='#38bdf8', linestyle='-', linewidth=0.8, alpha=0.65)
    for j in range(gy_num + 1):
        y = j * cell_h
        ax_main.axhline(y, color='#38bdf8', linestyle='-', linewidth=0.8, alpha=0.65)
        
    # Numerar celdas en los bordes
    for i in range(gx_num):
        ax_main.text(i * cell_w + cell_w/2, 18, f'{i}', color='#0284c7', fontsize=7.5, ha='center', fontweight='bold')
    for j in range(gy_num):
        ax_main.text(12, j * cell_h + cell_h/2, f'{j}', color='#0284c7', fontsize=7.5, va='center', fontweight='bold')
        
    # Marcar celdas que contienen CENTROS de motos
    celdas_con_centro = set()
    for c in cajas:
        ci = int(c['px_cx'] // cell_w)
        cj = int(c['px_cy'] // cell_h)
        if 0 <= ci < gx_num and 0 <= cj < gy_num:
            celdas_con_centro.add((ci, cj))
            # Dibujar punto rojo en el centro exacto
            ax_main.plot(c['px_cx'], c['px_cy'], 'ro', markersize=3.5)
            # Dibujar caja en verde tenue
            cv2_rect = patches.Rectangle((c['x0'], c['y0']), c['px_w'], c['px_h'], 
                                         linewidth=1.2, edgecolor='#22c55e', facecolor='none', alpha=0.8)
            ax_main.add_patch(cv2_rect)
            
    # Sombrear todas las celdas con centro en verde translúcido
    for (ci, cj) in celdas_con_centro:
        rect_celda = patches.Rectangle((ci * cell_w, cj * cell_h), cell_w, cell_h, 
                                       facecolor='#22c55e', alpha=0.18, edgecolor='none')
        ax_main.add_patch(rect_celda)
        
    # Seleccionar una celda específica para zoom y callout (la moto c0)
    c0 = cajas[0]
    zoom_ci = int(c0['px_cx'] // cell_w) # celda X
    zoom_cj = int(c0['px_cy'] // cell_h) # celda Y
    
    # Destacar la celda seleccionada en amarillo
    rect_sel = patches.Rectangle((zoom_ci * cell_w, zoom_cj * cell_h), cell_w, cell_h, 
                                 facecolor='#fde047', alpha=0.45, edgecolor='#eab308', linewidth=2.5)
    ax_main.add_patch(rect_sel)
    ax_main.text(zoom_ci * cell_w + 5, zoom_cj * cell_h + 15, f'Celda ({zoom_ci},{zoom_cj})\n$p_c=1$', 
                 color='#854d0e', fontsize=8, fontweight='bold', bbox=dict(facecolor='white', alpha=0.85, pad=1))
    
    # Destacar una celda vecina que tiene partes de moto pero NO su centro
    sin_centro_ci = zoom_ci - 1
    sin_centro_cj = zoom_cj
    rect_sin = patches.Rectangle((sin_centro_ci * cell_w, sin_centro_cj * cell_h), cell_w, cell_h, 
                                 facecolor='#ef4444', alpha=0.3, edgecolor='#dc2626', linewidth=2)
    ax_main.add_patch(rect_sin)
    ax_main.text(sin_centro_ci * cell_w + 5, sin_centro_cj * cell_h + 15, f'Celda ({sin_centro_ci},{sin_centro_cj})\n$p_c=0$', 
                 color='#991b1b', fontsize=8, fontweight='bold', bbox=dict(facecolor='white', alpha=0.85, pad=1))

    ax_main.set_title("Grilla Conceptual YOLO (16 × 9 Celdas) sobre Cámara A", fontsize=12, fontweight='bold', pad=10)
    ax_main.axis('off')
    
    # PANEL DERECHO SUPERIOR: ZOOM DE LA CELDA CON CENTRO
    ax_zoom = fig.add_subplot(gs[0, 1])
    
    # Recorte centrado en la celda zoom_ci, zoom_cj
    z_x0 = int(zoom_ci * cell_w - 40)
    z_y0 = int(zoom_cj * cell_h - 40)
    z_x1 = int((zoom_ci + 1) * cell_w + 40)
    z_y1 = int((zoom_cj + 1) * cell_h + 40)
    crop_zoom = img_rgb[z_y0:z_y1, z_x0:z_x1]
    ax_zoom.imshow(crop_zoom)
    
    # Dibujar marco de la celda dentro del crop
    cell_local_x0 = zoom_ci * cell_w - z_x0
    cell_local_y0 = zoom_cj * cell_h - z_y0
    rect_cell_local = patches.Rectangle((cell_local_x0, cell_local_y0), cell_w, cell_h, 
                                        linewidth=2.5, edgecolor='#0284c7', facecolor='#0284c7', alpha=0.15)
    ax_zoom.add_patch(rect_cell_local)
    
    # Eje local de la celda
    ax_zoom.text(cell_local_x0 + 3, cell_local_y0 + 12, '(0,0) local', color='#0284c7', fontsize=8, fontweight='bold')
    ax_zoom.text(cell_local_x0 + cell_w - 35, cell_local_y0 + cell_h - 5, '(1,1) local', color='#0284c7', fontsize=8, fontweight='bold')
    
    # Centro de la moto en coords locales
    mcx_local = c0['px_cx'] - z_x0
    mcy_local = c0['px_cy'] - z_y0
    ax_zoom.plot(mcx_local, mcy_local, 'ro', markersize=8)
    
    # Caja completa de la moto
    mbx0 = c0['x0'] - z_x0
    mby0 = c0['y0'] - z_y0
    rect_moto = patches.Rectangle((mbx0, mby0), c0['px_w'], c0['px_h'], 
                                  linewidth=2, edgecolor='#22c55e', facecolor='none')
    ax_zoom.add_patch(rect_moto)
    
    bx_celda = (c0['px_cx'] - zoom_ci * cell_w) / cell_w
    by_celda = (c0['px_cy'] - zoom_cj * cell_h) / cell_h
    
    ax_zoom.text(0.05, 0.95, f"DETALLE CELDA ({zoom_ci}, {zoom_cj}):\n"
                             f"Centro cae dentro -> pc = 1.0\n"
                             f"bx_local = {bx_celda:.2f} (con respecto a celda)\n"
                             f"by_local = {by_celda:.2f} (con respecto a celda)\n"
                             f"bw = 1.36 celdas (desborda la celda)\n"
                             f"bh = 0.87 celdas",
                 transform=ax_zoom.transAxes, fontsize=8.5, va='top', fontweight='bold',
                 bbox=dict(facecolor='white', alpha=0.9, pad=3, edgecolor='#0284c7'))
    ax_zoom.set_title(f"Zoom Celda ({zoom_ci}, {zoom_cj}): Normalización Local", fontsize=10.5, fontweight='bold')
    ax_zoom.axis('off')
    
    # PANEL DERECHO INFERIOR: REGLA DE ORO EXPLICADA
    ax_info = fig.add_subplot(gs[1, 1])
    ax_info.axis('off')
    
    texto_regla = (
        "REGLA DE ORO DE ASIGNACIÓN YOLO:\n\n"
        "• ¿Quién es responsable de detectar la moto?\n"
        "  ÚNICA y EXCLUSIVAMENTE la celda que contiene el\n"
        "  CENTRO del bounding box de la moto.\n\n"
        "• Celda Verde/Amarilla: (p_c = 1.0)\n"
        "  Contiene el punto central rojo. Predice el vector\n"
        "  y = [1.0, b_x_local, b_y_local, b_w, b_h, 1.0]^T.\n\n"
        "• Celda Roja: (p_c = 0.0)\n"
        "  Aunque la llanta trasera o el escape cruzan por ella,\n"
        "  NO contiene el centro. Por tanto, se codifica\n"
        "  con p_c = 0.0 (sin objeto).\n\n"
        "• Hiperparámetro de Grilla:\n"
        "  Grilla más fina (S x S mayor) -> mayor capacidad\n"
        "  para separar motos cercanas sin colisión de centros."
    )
    ax_info.text(0.05, 0.95, texto_regla, transform=ax_info.transAxes, fontsize=9.5, va='top',
                bbox=dict(boxstyle='round,pad=0.6', facecolor='#f8fafc', edgecolor='#94a3b8'))
    
    plt.tight_layout()
    plt.savefig(SALIDA_DIR / "fig5_grilla_yolo.png", bbox_inches='tight', dpi=200)
    plt.close()

# -------------------------------------------------------------
# FIGURA 6: Grillas Multiescala P3, P4, P5 (YOLO26s Moderno)
# -------------------------------------------------------------
def generar_figura_6():
    print("Generando Figura 6: Grillas Multiescala P3, P4, P5...")
    img = cv2.imread(str(IMG_E1_A))
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    
    # 1. P3: Stride 8 (160 x 90 celdas)
    img_p3 = img_rgb.copy()
    axes[0].imshow(img_p3)
    # Dibujar muestra de grilla densa en la zona lejana superior
    for x in range(0, 1280, 16): # muestreo visual para que no sea negro total
        axes[0].axvline(x, color='#38bdf8', linewidth=0.4, alpha=0.4)
    for y in range(0, 720, 16):
        axes[0].axhline(y, color='#38bdf8', linewidth=0.4, alpha=0.4)
    # Resaltar motos pequeñas del fondo
    rect_p3 = patches.Rectangle((400, 180), 300, 120, linewidth=2, edgecolor='#ef4444', facecolor='none', linestyle='--')
    axes[0].add_patch(rect_p3)
    axes[0].text(550, 170, 'Motos Lejanas (24-50 px)', color='#ef4444', fontsize=9, fontweight='bold', ha='center',
                 bbox=dict(facecolor='white', alpha=0.9, pad=1.5))
    axes[0].set_title("Nivel P3: Stride 8 (160 × 90 celdas)\nEspecializado en motos pequeñas y lejanas", fontsize=11, fontweight='bold')
    axes[0].axis('off')
    
    # 2. P4: Stride 16 (80 x 45 celdas)
    img_p4 = img_rgb.copy()
    axes[1].imshow(img_p4)
    for x in range(0, 1280, 32):
        axes[1].axvline(x, color='#10b981', linewidth=0.7, alpha=0.6)
    for y in range(0, 720, 32):
        axes[1].axhline(y, color='#10b981', linewidth=0.7, alpha=0.6)
    rect_p4 = patches.Rectangle((200, 260), 450, 200, linewidth=2, edgecolor='#10b981', facecolor='none', linestyle='--')
    axes[1].add_patch(rect_p4)
    axes[1].text(425, 250, 'Motos Medianas (Pasillos Centrales)', color='#059669', fontsize=9, fontweight='bold', ha='center',
                 bbox=dict(facecolor='white', alpha=0.9, pad=1.5))
    axes[1].set_title("Nivel P4: Stride 16 (80 × 45 celdas)\nEspecializado en motos a distancia intermedia", fontsize=11, fontweight='bold')
    axes[1].axis('off')
    
    # 3. P5: Stride 32 (40 x 22 celdas)
    img_p5 = img_rgb.copy()
    axes[2].imshow(img_p5)
    for x in range(0, 1280, 64):
        axes[2].axvline(x, color='#f59e0b', linewidth=1.0, alpha=0.7)
    for y in range(0, 720, 64):
        axes[2].axhline(y, color='#f59e0b', linewidth=1.0, alpha=0.7)
    rect_p5 = patches.Rectangle((50, 320), 400, 320, linewidth=2, edgecolor='#f59e0b', facecolor='none', linestyle='--')
    axes[2].add_patch(rect_p5)
    axes[2].text(250, 310, 'Motos Grandes (Primer Plano)', color='#d97706', fontsize=9, fontweight='bold', ha='center',
                 bbox=dict(facecolor='white', alpha=0.9, pad=1.5))
    axes[2].set_title("Nivel P5: Stride 32 (40 × 22 celdas)\nEspecializado en motos grandes en primer plano", fontsize=11, fontweight='bold')
    axes[2].axis('off')
    
    plt.tight_layout()
    plt.savefig(SALIDA_DIR / "fig6_grillas_multiescala.png", bbox_inches='tight', dpi=200)
    plt.close()

# -------------------------------------------------------------
# FIGURA 7: Variabilidad del Dataset Sintético (UE 5.8)
# -------------------------------------------------------------
def generar_figura_7():
    print("Generando Figura 7: Condiciones del Dataset Sintético...")
    # Rutas
    p_dia = Path("docs/capturas/camara_dia_C.jpg")
    p_noche = Path("docs/capturas/camara_noche_A.jpg")
    p_lluvia = Path("docs/capturas/camara_noche_lluvia_A.jpg")
    p_trans = Path("docs/capturas/transicion_anochecer_B.jpg")
    
    imgs = [
        ("Día Soleado (Cámara C) - mAP50: 0.990", p_dia),
        ("Lluvia y Charcos (Cámara A) - mAP50: 0.982", p_lluvia),
        ("Transición / Atardecer (Cámara B) - mAP50: 0.989", p_trans),
        ("Noche y Farolas (Cámara A) - mAP50: 0.980", p_noche),
    ]
    
    fig, axes = plt.subplots(2, 2, figsize=(14, 8))
    axes = axes.flatten()
    
    for idx, (titulo, ruta) in enumerate(imgs):
        if ruta.exists():
            im = cv2.cvtColor(cv2.imread(str(ruta)), cv2.COLOR_BGR2RGB)
            axes[idx].imshow(im)
        else:
            axes[idx].text(0.5, 0.5, f"Ruta {ruta.name} no encontrada", ha='center')
        axes[idx].set_title(titulo, fontsize=11, fontweight='bold', color='#1e293b')
        axes[idx].axis('off')
        
    plt.tight_layout()
    plt.savefig(SALIDA_DIR / "fig7_condiciones.png", bbox_inches='tight', dpi=200)
    plt.close()

# -------------------------------------------------------------
# FIGURA 8: Detección YOLO a Puestos Libres (Fase 7)
# -------------------------------------------------------------
def generar_figura_8():
    print("Generando Figura 8: YOLO hacia Puestos Libres...")
    p_cajas = Path("docs/capturas/fase5_cajas_e00002_B.jpg")
    p_mapa = Path("runs/puestos/vivo/mapa.png")
    
    fig, axes = plt.subplots(1, 2, figsize=(14, 6), width_ratios=[1.2, 0.8])
    
    if p_cajas.exists():
        im_cajas = cv2.cvtColor(cv2.imread(str(p_cajas)), cv2.COLOR_BGR2RGB)
        axes[0].imshow(im_cajas)
    axes[0].set_title("1. Inferencia YOLO en Vivo (Cámara B)\nDetección robusta de motos bajo perspectiva y lluvia", fontsize=11, fontweight='bold')
    axes[0].axis('off')
    
    if p_mapa.exists():
        im_mapa = cv2.cvtColor(cv2.imread(str(p_mapa)), cv2.COLOR_BGR2RGB)
        axes[1].imshow(im_mapa)
    axes[1].set_title("2. Mapa Cenital de Puestos Libres (Fase 7)\nVerde = Libre | Rojo = Ocupado | Acierto 96.3%", fontsize=11, fontweight='bold')
    axes[1].axis('off')
    
    plt.tight_layout()
    plt.savefig(SALIDA_DIR / "fig8_puestos_mapa.png", bbox_inches='tight', dpi=200)
    plt.close()

if __name__ == "__main__":
    generar_figura_1()
    generar_figura_2()
    generar_figura_3()
    generar_figura_4()
    generar_figura_5()
    generar_figura_6()
    generar_figura_7()
    generar_figura_8()
    print("¡Todas las figuras generadas exitosamente!")
