"""Genera el documento PDF completo de YOLO Explicado aplicado al proyecto ParqueaderoMotos."""
import os
import sys
from pathlib import Path
import cv2
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.backends.backend_pdf import PdfPages
import numpy as np

# Configuración base de matplotlib
plt.rcParams['font.sans-serif'] = 'DejaVu Sans'
plt.rcParams['font.family'] = 'sans-serif'

PDF_SALIDA = Path("docs/YOLO_Explicado_ParqueaderoMotos.pdf")
PDF_SALIDA.parent.mkdir(parents=True, exist_ok=True)

PAGINAS_DIR = Path("docs/yolo_explicado_paginas")
PAGINAS_DIR.mkdir(parents=True, exist_ok=True)

def crear_lienzo(titulo_seccion, subseccion, num_pagina, total_paginas=11):
    fig = plt.figure(figsize=(8.5, 11), dpi=200)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis('off')

    # Barra superior (Header)
    header = patches.Rectangle((0, 0.94), 1, 0.06, facecolor='#0f172a', edgecolor='none')
    ax.add_patch(header)
    ax.plot([0, 1], [0.94, 0.94], color='#38bdf8', lw=1.5)
    
    ax.text(0.04, 0.965, 'PARQUEADEROMOTOS · UNIVERSIDAD DE LA AMAZONIA', color='#38bdf8', fontsize=8, fontweight='bold', va='center')
    ax.text(0.96, 0.965, f'{titulo_seccion.upper()}', color='white', fontsize=8, fontweight='bold', ha='right', va='center')

    # Subencabezado en el lienzo
    ax.text(0.04, 0.915, titulo_seccion, color='#0f172a', fontsize=14, fontweight='bold', va='center')
    ax.text(0.04, 0.895, subseccion, color='#0284c7', fontsize=9.5, fontweight='bold', va='center')
    ax.plot([0.04, 0.96], [0.88, 0.88], color='#e2e8f0', lw=1)

    # Barra inferior (Footer)
    ax.plot([0.04, 0.96], [0.04, 0.04], color='#cbd5e1', lw=1)
    ax.text(0.04, 0.025, 'Proyecto de Visión Computacional · Inteligencia Computacional 2 · UE 5.8 + Ultralytics YOLO26s', color='#64748b', fontsize=7.5, va='center')
    ax.text(0.96, 0.025, f'Página {num_pagina} de {total_paginas}', color='#0f172a', fontsize=8, fontweight='bold', ha='right', va='center')

    return fig, ax

def dibujar_tarjeta(ax, x, y, w, h, bg_color='#f8fafc', border_color='#cbd5e1', lw=1, radius=0.01):
    box = patches.FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad={radius}", 
                                 facecolor=bg_color, edgecolor=border_color, linewidth=lw)
    ax.add_patch(box)

def insertar_imagen(fig, ruta_img, x, y, w, h, titulo=None):
    ax_img = fig.add_axes([x, y, w, h])
    if Path(ruta_img).exists():
        im = cv2.cvtColor(cv2.imread(str(ruta_img)), cv2.COLOR_BGR2RGB)
        ax_img.imshow(im)
    else:
        ax_img.text(0.5, 0.5, f"Imagen no encontrada:\n{Path(ruta_img).name}", ha='center', va='center', fontsize=9)
    ax_img.axis('off')
    if titulo:
        ax_img.set_title(titulo, fontsize=8.5, fontweight='bold', color='#1e293b', pad=4)

def guardar_pagina(fig, pdf, num):
    pdf.savefig(fig)
    fig.savefig(PAGINAS_DIR / f"pagina_{num:02d}.png", dpi=200, bbox_inches='tight')
    plt.close()

# =========================================================================
# PÁGINA 1: PORTADA Y FICHA TÉCNICA DEL PROYECTO
# =========================================================================
def pagina_1(pdf):
    fig = plt.figure(figsize=(8.5, 11), dpi=200)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis('off')

    # Fondo decorativo superior
    fondo_top = patches.Rectangle((0, 0.62), 1, 0.38, facecolor='#0f172a', edgecolor='none')
    ax.add_patch(fondo_top)
    ax.plot([0, 1], [0.62, 0.62], color='#0284c7', lw=3)

    # Títulos principales
    ax.text(0.06, 0.94, 'UNIVERSIDAD DE LA AMAZONIA · INGENIERÍA DE SISTEMAS', color='#38bdf8', fontsize=9, fontweight='bold')
    ax.text(0.06, 0.915, 'INTELIGENCIA COMPUTACIONAL 2 · PROYECTO DE VISIÓN POR COMPUTADOR', color='#94a3b8', fontsize=8, fontweight='bold')
    
    ax.text(0.06, 0.84, 'DETECCIÓN DE OBJETOS CON YOLO:', color='white', fontsize=18, fontweight='bold')
    ax.text(0.06, 0.80, 'FUNDAMENTOS TEÓRICOS Y APLICACIÓN AL PARQUEADERO DE MOTOS', color='#38bdf8', fontsize=14, fontweight='bold')
    
    subt = (
        "Compendio técnico exhaustivo: de la formulación matricial, cuadrículas S×S y Supresión de No Máximos (NMS)\n"
        "al despliegue de un detector YOLO26s en un gemelo digital fotorrealista de 340 puestos bajo Unreal Engine 5.8."
    )
    ax.text(0.06, 0.74, subt, color='#cbd5e1', fontsize=9, linespacing=1.4)

    # Badges
    badges = [
        ("Arquitectura", "YOLO26s (1280 px)", "#0284c7"),
        ("Simulador", "Unreal Engine 5.8", "#10b981"),
        ("Hardware", "RTX 4060 8GB", "#8b5cf6"),
        ("Métricas", "mAP50: 0.987 | mAP50-95: 0.843", "#f59e0b")
    ]
    bx = 0.06
    for cat, val, col in badges:
        ax.text(bx, 0.66, f" {cat}: {val} ", color='white', fontsize=8, fontweight='bold',
                bbox=dict(boxstyle='round,pad=0.4', facecolor=col, edgecolor='none'))
        bx += 0.23

    # Imágenes de portada
    insertar_imagen(fig, 'docs/capturas/fase1_cenital.png', 0.06, 0.36, 0.42, 0.23, 'Gemelo Digital 3D (Vista Cenital 340 Puestos)')
    insertar_imagen(fig, 'docs/capturas/fase2_cobertura_camaras.png', 0.52, 0.36, 0.42, 0.23, 'Cobertura de las 3 Cámaras de Seguridad (A, B, C)')

    # Ficha Técnica y Resumen
    dibujar_tarjeta(ax, 0.06, 0.08, 0.88, 0.25, bg_color='#f8fafc', border_color='#cbd5e1')
    
    ax.text(0.08, 0.30, 'CONTEXTO ACADÉMICO Y OBJETIVO INGENIERIL', color='#0f172a', fontsize=11, fontweight='bold')
    
    texto_resumen = (
        "• Contexto Real: Monitoreo inteligente de ocupación de motocicletas en la Universidad de la Amazonia (Florencia, Caquetá).\n"
        "  Debido a restricciones de acceso al circuito cerrado de televisión institucional, se construyó un gemelo digital fotorrealista\n"
        "  en Unreal Engine 5.8 que reproduce con precisión milimétrica la topología de 340 puestos de parqueo y 3 cámaras de vigilancia a 6 m.\n"
        "• Algoritmo Central: Implementación del detector YOLO (You Only Look Once), algoritmo rey en visión por computador en tiempo real.\n"
        "  A diferencia de los métodos de ventana deslizante, YOLO procesa la imagen completa en una única pasada de red convolucional.\n"
        "• Flujo Integral: Generación sintética (3,000 imágenes, 1,000 escenas) -> Anotación 3D automática -> Entrenamiento YOLO26s ->\n"
        "  Fusión geométrica multicámara con regresión logística -> Estimación en vivo de puestos libres con un 96.34% de exactitud global.\n"
        "• Propósito de esta Guía: Explicar todos y cada uno de los conceptos teóricos de la arquitectura YOLO (grillas, tensores de predicción,\n"
        "  IoU, NMS, pérdidas multiescala) aterrizados con la evidencia empírica, datos y capturas reales generadas en nuestro proyecto."
    )
    ax.text(0.08, 0.28, texto_resumen, color='#334155', fontsize=8.5, va='top', linespacing=1.45)

    # Footer
    ax.plot([0.06, 0.94], [0.05, 0.05], color='#cbd5e1', lw=1)
    ax.text(0.06, 0.03, 'Camilo Avellaneda & Equipo · Inteligencia Computacional 2 · 2026', color='#64748b', fontsize=7.5)
    ax.text(0.94, 0.03, 'Página 1 de 11', color='#0f172a', fontsize=8, fontweight='bold', ha='right')

    guardar_pagina(fig, pdf, 1)

# =========================================================================
# PÁGINA 2: CLASIFICACIÓN, LOCALIZACIÓN Y DETECCIÓN
# =========================================================================
def pagina_2(pdf):
    fig, ax = crear_lienzo("1. Fundamentos: Clasificación, Localización y Detección", 
                           "Diferencias conceptuales y por qué las técnicas tradicionales fallan en videovigilancia", 2)

    # Tarjeta explicativa de los 3 conceptos
    dibujar_tarjeta(ax, 0.04, 0.58, 0.92, 0.28, bg_color='#f8fafc', border_color='#cbd5e1')
    ax.text(0.06, 0.84, 'LOS TRES NIVELES DE ABSTRACCIÓN EN VISIÓN POR COMPUTADOR', color='#0f172a', fontsize=11, fontweight='bold')
    
    t_conceptos = (
        "En el procesamiento digital de imágenes con redes convolucionales (CNN), existen tres tareas estrechamente vinculadas pero con\n"
        "objetivos matemáticos y salidas computacionales marcadamente distintas:\n\n"
        "1. Clasificación de Imágenes: Responde a la pregunta ¿Qué objeto principal está presente? Se le entrega a la red un recorte o\n"
        "   imagen y la salida es un vector de probabilidades sobre un conjunto fijo de categorías (ej. 'moto' vs 'fondo'). No provee ninguna\n"
        "   información sobre la ubicación espacial ni sobre las coordenadas del objeto dentro de la escena.\n\n"
        "2. Localización de Objetos: Responde a la pregunta ¿Dónde se encuentra ese objeto? Asume la presencia de un único objeto de interés\n"
        "   y entrega dos salidas: la categoría del objeto y un Bounding Box (caja delimitadora) caracterizado por 4 números [bx, by, bw, bh].\n\n"
        "3. Detección de Objetos (Object Detection): Responde a la pregunta ¿Cuántos objetos hay, qué son y dónde está cada uno? Esta es la\n"
        "   tarea real requerida en el Parqueadero de Motos. En una imagen de alta resolución (1280x720) capturada por la Cámara A o B,\n"
        "   coexisten decenas de motos distribuidas por los pasillos, con orientaciones arbitrarias, oclusiones mutuas y escalas dispares."
    )
    ax.text(0.06, 0.815, t_conceptos, color='#334155', fontsize=8.3, va='top', linespacing=1.35)

    # Insertar Figura 1 del proyecto
    insertar_imagen(fig, 'docs/yolo_explicado_img/fig1_conceptos.png', 0.04, 0.28, 0.92, 0.28,
                    'Figura 1: Demostración visual de los tres conceptos aplicada a motocicletas de nuestro dataset (Cámara A)')

    # Tarjeta inferior: Ventanas deslizantes vs YOLO
    dibujar_tarjeta(ax, 0.04, 0.06, 0.92, 0.20, bg_color='#eff6ff', border_color='#93c5fd')
    ax.text(0.06, 0.24, 'EL PROBLEMA DE LAS VENTANAS DESLIZANTES (SLIDING WINDOWS) Y LA REVOLUCIÓN DE YOLO', color='#1e3a8a', fontsize=10.5, fontweight='bold')
    
    t_sliding = (
        "• El enfoque clásico anterior a YOLO consistía en tomar una ventana cuadrada, deslizarla píxel a píxel por toda la imagen y ejecutar una\n"
        "  red convolucional en cada paso. Para detectar motos de diferentes tamaños (primer plano vs lejanas), se debía repetir el barrido completo\n"
        "  con 5 a 10 tamaños de ventana distintos. En una imagen de 1280x720, esto requería evaluar la red entre 5,000 y 20,000 veces por cuadro.\n"
        "• Imposibilidad en Tiempo Real: En nuestro sistema de monitoreo, con 3 cámaras simultáneas refrescando cada 2 segundos, un método de\n"
        "  ventana deslizante saturaría de inmediato la GPU RTX 4060, tardando más de 15 segundos por cuadro e impidiendo la vigilancia en vivo.\n"
        "• La Solución YOLO ('You Only Look Once'): Divide la imagen en una cuadrícula estructurada y procesa la imagen COMPLETA una única vez.\n"
        "  La red convolucional genera todas las probabilidades y todas las coordenadas de bounding boxes en una única pasada directa (feed-forward)."
    )
    ax.text(0.06, 0.215, t_sliding, color='#1e293b', fontsize=8.2, va='top', linespacing=1.35)

    guardar_pagina(fig, pdf, 2)

# =========================================================================
# PÁGINA 3: CODIFICACIÓN NUMÉRICA DEL BOUNDING BOX
# =========================================================================
def pagina_3(pdf):
    fig, ax = crear_lienzo("2. Codificación Numérica del Bounding Box", 
                           "Representación vectorial de la detección y normalización matemática de coordenadas", 3)

    # Explicación del vector
    dibujar_tarjeta(ax, 0.04, 0.63, 0.92, 0.23, bg_color='#f8fafc', border_color='#cbd5e1')
    ax.text(0.06, 0.84, 'EL VECTOR DE PREDICCIONES: DE PÍXELES VISUALES A TENSORES NUMÉRICOS', color='#0f172a', fontsize=11, fontweight='bold')
    
    t_vec = (
        "Las redes neuronales no dibujan rectángulos de colores; su salida matemática es un tensor numérico. Cada bounding box predicho por\n"
        "el algoritmo se parametriza mediante un vector y compuesto por los siguientes elementos fundamentales:\n\n"
        "  y = [ p_c,  b_x,  b_y,  b_w,  b_h,  c_0 ]^T\n\n"
        "• p_c (o p_r): Probabilidad de objeto ('objectness score'). Indica el grado de certeza de que exista un objeto de interés en dicha región.\n"
        "  Toma valores entre 0.0 (fondo/asfalto vacío) y 1.0 (objeto completamente confirmado).\n"
        "• b_x, b_y: Coordenadas del CENTRO geométrico del bounding box, normalizadas en el rango [0.0, 1.0]. El origen (0,0) es la esquina\n"
        "  superior izquierda de la imagen (o celda) y (1,1) la esquina inferior derecha.\n"
        "• b_w, b_h: Ancho (width) y alto (height) de la caja delimitadora, igualmente normalizados respecto a las dimensiones de la imagen.\n"
        "• c_0: Probabilidad de clase. En nuestro proyecto tenemos 1 clase de interés (0: 'moto'), por lo que un valor de 1.0 indica categoría moto."
    )
    ax.text(0.06, 0.815, t_vec, color='#334155', fontsize=8.3, va='top', linespacing=1.3)

    # Insertar Figura 2 del proyecto
    insertar_imagen(fig, 'docs/yolo_explicado_img/fig2_vector_caja.png', 0.04, 0.28, 0.92, 0.33,
                    'Figura 2: Normalización de coordenadas y vector de predicción sobre una moto real del dataset (dataset/crudo/labels/e00001_A.txt)')

    # Tarjeta inferior: Ejemplo cuantitativo real
    dibujar_tarjeta(ax, 0.04, 0.06, 0.92, 0.20, bg_color='#fefce8', border_color='#fef08a')
    ax.text(0.06, 0.24, 'EJEMPLO NUMÉRICO EXACTO EXTRAÍDO DE NUESTRO DATASET (Cámara A, Resolución 1280 × 720)', color='#854d0e', fontsize=10.5, fontweight='bold')
    
    t_calc = (
        "• Etiqueta en formato YOLO (e00001_A.txt):  0  0.198149  0.439031  0.085164  0.097124\n"
        "• Cálculo de Centro Real:   X_centro = 0.198149 × 1280 px = 253.6 px  |  Y_centro = 0.439031 × 720 px = 316.1 px\n"
        "• Cálculo de Dimensiones:    Ancho = 0.085164 × 1280 px = 109.0 px    |  Alto = 0.097124 × 720 px = 69.9 px\n"
        "• Esquinas de la Caja (OpenCV):  X0 = 253.6 - (109.0 / 2) = 199.1 px   |  Y0 = 316.1 - (69.9 / 2) = 281.2 px\n"
        "                                 X1 = 253.6 + (109.0 / 2) = 308.1 px   |  Y1 = 316.1 + (69.9 / 2) = 351.1 px\n"
        "• ¿Qué almacena una celda de asfalto vacío o pared de la caseta?  y_vacio = [ 0.0, ?, ?, ?, ?, ? ]^T. Al tener p_c = 0.0, el modelo\n"
        "  ignora los restantes 5 componentes, optimizando enormemente la memoria y el procesamiento en la supresión de falsos positivos."
    )
    ax.text(0.06, 0.215, t_calc, color='#1e293b', fontsize=8.2, va='top', linespacing=1.35)

    guardar_pagina(fig, pdf, 3)

# =========================================================================
# PÁGINA 4: INTERSECCIÓN SOBRE UNIÓN (IoU)
# =========================================================================
def pagina_4(pdf):
    fig, ax = crear_lienzo("3. Intersección sobre Unión (IoU - Intersection over Union)", 
                           "Cuantificación de precisión espacial y métricas de desempeño mAP50 / mAP50-95", 4)

    # Explicación conceptual
    dibujar_tarjeta(ax, 0.04, 0.63, 0.92, 0.23, bg_color='#f8fafc', border_color='#cbd5e1')
    ax.text(0.06, 0.84, 'MÉTRICA FUNDAMENTAL DE AJUSTE ESPACIAL: FORMULACIÓN MATEMÁTICA DE IoU', color='#0f172a', fontsize=11, fontweight='bold')
    
    t_iou = (
        "Los modelos de deep learning difícilmente producen una caja que coincida al 100% con la anotación humana o sintética (Ground Truth).\n"
        "Para cuantificar el grado de solapamiento entre la caja ideal B_gt y la caja predicha B_pred, se emplea el índice de Jaccard o IoU:\n\n"
        "                                           Área(B_gt ∩ B_pred)         Área de Intersección\n"
        "                             IoU  =  ─────────────────────────────  =  ────────────────────\n"
        "                                           Área(B_gt ∪ B_pred)            Área de Unión\n\n"
        "• Caso Pésimo (IoU = 0.0): Las dos cajas son disjuntas (no comparten ningún píxel). Representa un fallo total de detección.\n"
        "• Caso Real ParqueaderoMotos (IoU ≈ 0.80 - 0.88): La caja predicha encierra el cuerpo de la moto con leves discrepancias en los espejos.\n"
        "• Caso Ideal (IoU = 1.0): Superposición geométrica absoluta y perfecta, inalcanzable en la práctica debido al ruido de digitalización."
    )
    ax.text(0.06, 0.815, t_iou, color='#334155', fontsize=8.3, va='top', linespacing=1.3)

    # Insertar Figura 3
    insertar_imagen(fig, 'docs/yolo_explicado_img/fig3_iou.png', 0.04, 0.28, 0.92, 0.33,
                    'Figura 3: Medición de IoU sobre una moto del parqueadero: Ground Truth (verde) vs Predicción YOLO (amarillo)')

    # Tarjeta inferior: mAP50 y mAP50-95
    dibujar_tarjeta(ax, 0.04, 0.06, 0.92, 0.20, bg_color='#f0fdf4', border_color='#86efac')
    ax.text(0.06, 0.24, 'CÓMO INTERPRETAR LAS MÉTRICAS DE EVALUACIÓN DE NUESTRO MODELO (evaluacion.json)', color='#14532d', fontsize=10.5, fontweight='bold')
    
    t_map = (
        "• Umbral de Aceptación (mAP50 = 0.987): Para considerar que una predicción es un Verdadero Positivo (TP), se exige que su IoU con respecto\n"
        "  al ground truth sea de al menos 0.50. Nuestro modelo final alcanzó un sobresaliente 98.7% de mAP50 sobre las 300 imágenes del conjunto de test.\n"
        "• Rigor Métrico (mAP50-95 = 0.843): Evaluar solo a IoU=0.50 es indulgente. mAP50-95 promedia el desempeño a través de 10 umbrales de IoU\n"
        "  crecientes: 0.50, 0.55, 0.60, ..., 0.95. Un valor de 0.843 demuestra que nuestras cajas no solo 'tocan' la moto, sino que se ajustan fielmente.\n"
        "• Función de Pérdida CIoU (Complete IoU): Durante el entrenamiento de YOLO26s, la regresión de coordenadas no usa error cuadrático simple\n"
        "  (MSE), sino CIoU Loss, que penaliza simultáneamente: (1) el área de solapamiento, (2) la distancia euclidiana entre centros y (3) la discrepancia\n"
        "  en la relación de aspecto (aspect ratio) entre el ancho y el alto de la motocicleta."
    )
    ax.text(0.06, 0.215, t_map, color='#1e293b', fontsize=8.2, va='top', linespacing=1.35)

    guardar_pagina(fig, pdf, 4)

# =========================================================================
# PÁGINA 5: SUPRESIÓN DE NO MÁXIMOS (NMS)
# =========================================================================
def pagina_5(pdf):
    fig, ax = crear_lienzo("4. Supresión de No Máximos (Non-Max Suppression - NMS)", 
                           "Depuración de predicciones redundantes y resolución de oclusiones en filas densas", 5)

    # Explicación conceptual
    dibujar_tarjeta(ax, 0.04, 0.63, 0.92, 0.23, bg_color='#f8fafc', border_color='#cbd5e1')
    ax.text(0.06, 0.84, 'EL PROBLEMA DE LAS MÚLTIPLES DETECCIONES POR OBJETO Y EL ALGORITMO NMS', color='#0f172a', fontsize=11, fontweight='bold')
    
    t_nms = (
        "Debido a la naturaleza densa de las grillas y los mapas de características, varias celdas contiguas suelen activarse simultáneamente\n"
        "frente a una misma motocicleta. El algoritmo genera decenas de cajas candidatas que compiten por el mismo objeto. NMS realiza una\n"
        "limpieza voraz (greedy) siguiendo un procedimiento riguroso de cuatro pasos:\n\n"
        "• Paso 1 (Filtro de Umbral de Confianza): Se descartan de inmediato todas las cajas candidatas cuya probabilidad p_c sea menor al umbral\n"
        "  mínimo (por ejemplo, p_c < 0.25). Esto elimina ruidos en el asfalto y sombras tenues de árboles.\n"
        "• Paso 2 (Selección del Máximo): De las cajas sobrevivientes, se selecciona la que posea la mayor confianza (ej. p_c = 0.94) y se declara\n"
        "  como detección confirmada definitiva.\n"
        "• Paso 3 (Supresión por IoU): Se calcula el IoU entre la caja dominante y todas las demás. Aquellas con IoU > 0.70 (umbral definido en\n"
        "  runs/motos/final/args.yaml) se descartan por considerarse duplicados redundantes de la misma moto.\n"
        "• Paso 4 (Iteración): Se repiten los pasos 2 y 3 con las cajas restantes hasta que no quede ninguna por evaluar."
    )
    ax.text(0.06, 0.815, t_nms, color='#334155', fontsize=8.3, va='top', linespacing=1.3)

    # Insertar Figura 4
    insertar_imagen(fig, 'docs/yolo_explicado_img/fig4_nms.png', 0.04, 0.28, 0.92, 0.33,
                    'Figura 4: Paso a paso del algoritmo NMS en el parqueadero: de múltiples propuestas a una caja limpia por moto')

    # Tarjeta inferior: Motos contiguas y oclusiones
    dibujar_tarjeta(ax, 0.04, 0.06, 0.92, 0.20, bg_color='#fdf2f8', border_color='#fbcfe8')
    ax.text(0.06, 0.24, 'RESOLUCIÓN DE MOTOS CONTIGUAS Y OCLUSIONES EN EL PARQUEADERO', color='#831843', fontsize=10.5, fontweight='bold')
    
    t_contig = (
        "• Separación Entre Puestos (100 cm): En el lote, los puestos están espaciados cada 1.0 m. En los módulos Doble 1 a 6, las motos se estacionan\n"
        "  espalda con espalda y hombro a hombro. En vista en perspectiva desde 6 m de altura, los manubrios y espejos se superponen visualmente.\n"
        "• ¿Por qué NMS no elimina la moto vecina? Aunque dos motos estén muy cerca, sus centros geométricos (bx, by) están separados en la imagen.\n"
        "  El IoU entre dos cajas de motos contiguas suele oscilar entre 0.15 y 0.38, muy por debajo del umbral iou = 0.70 configurado para NMS.\n"
        "  En consecuencia, ambas sobreviven como predicciones independientes y legítimas.\n"
        "• El Desafío de la Fila del Fondo: En las filas más lejanas a la Cámara A (módulos Doble 5 y 6), la perspectiva comprime el espacio visual.\n"
        "  Allí el IoU entre motos vecinas aumenta a ~0.55. El ajuste riguroso del umbral NMS a 0.70 garantiza que no se fusionen en una sola caja."
    )
    ax.text(0.06, 0.215, t_contig, color='#1e293b', fontsize=8.2, va='top', linespacing=1.35)

    guardar_pagina(fig, pdf, 5)

# =========================================================================
# PÁGINA 6: LA GRILLA DE YOLO (S x S) EN PARQUEADEROMOTOS
# =========================================================================
def pagina_6(pdf):
    fig, ax = crear_lienzo("5. La Grilla de YOLO (S × S) en ParqueaderoMotos", 
                           "La Regla de Oro de Asignación por Centro y la Normalización Local de Celdas", 6)

    # Explicación conceptual de la grilla
    dibujar_tarjeta(ax, 0.04, 0.63, 0.92, 0.23, bg_color='#f8fafc', border_color='#cbd5e1')
    ax.text(0.06, 0.84, 'EL PRINCIPIO DE LA CUADRÍCULA: DIVISIÓN DISCRETA DEL PLANO DE IMAGEN', color='#0f172a', fontsize=11, fontweight='bold')
    
    t_grid = (
        "El núcleo arquitectónico que diferencia a YOLO de cualquier detector clásico es la división de la imagen en una cuadrícula de S × S celdas\n"
        "(o Sx × Sy según la relación de aspecto 16:9). En una imagen de 1280×720 píxeles, podemos estructurar una grilla conceptual de 16 × 9 celdas,\n"
        "donde cada celda abarca exactamente un bloque cuadrado de 80 × 80 píxeles.\n\n"
        "LA REGLA DE ORO DE ASIGNACIÓN EN YOLO:\n"
        "• Un objeto pertenece ÚNICA Y EXCLUSIVAMENTE a la celda en la que cae el CENTRO GEOMÉTRICO de su Bounding Box.\n"
        "• Si el centro (bx, by) de la moto cae en la celda (i, j), dicha celda es la ÚNICA responsable de predecir esa moto y su vector llevará p_c = 1.0.\n"
        "• ¿Qué ocurre si la rueda trasera, el escape o el retrovisor invaden las celdas vecinas (i-1, j) o (i+1, j)?\n"
        "  Dichas celdas NO contienen el centro. Por tanto, para ese objeto, se codifican con p_c = 0.0 (o no son responsables de él).\n"
        "• Esta regla impide que múltiples celdas se disputen arbitrariamente la autoría del objeto durante el cálculo de la función de pérdida."
    )
    ax.text(0.06, 0.815, t_grid, color='#334155', fontsize=8.3, va='top', linespacing=1.3)

    # Insertar Figura 5 (LA GRILLA S x S EN PARQUEADEROMOTOS)
    insertar_imagen(fig, 'docs/yolo_explicado_img/fig5_grilla_yolo.png', 0.04, 0.28, 0.92, 0.33,
                    'Figura 5: Grilla conceptual (16 × 9) sobre la Cámara A: celdas activas (p_c=1), celdas de borde (p_c=0) y zoom de normalización local')

    # Tarjeta inferior: Normalización local vs global
    dibujar_tarjeta(ax, 0.04, 0.06, 0.92, 0.20, bg_color='#f0fdfa', border_color='#99f6e4')
    ax.text(0.06, 0.24, 'NORMALIZACIÓN LOCAL EN LA CELDA: COORDENADAS RELATIVAS Y DESBORDAMIENTO', color='#115e59', fontsize=10.5, fontweight='bold')
    
    t_local = (
        "• Centro Relativo a la Celda (bx_local, by_local): En la formulación de YOLO, el centro de la caja se predice respecto a la esquina superior\n"
        "  izquierda de la celda responsable (0,0 local) mediante la función sigmoide:  bx_local = σ(tx) ∈ [0, 1]  y  by_local = σ(ty) ∈ [0, 1].\n"
        "  Esto garantiza matemáticamente que el centro predicho nunca se escape fuera de los límites de la celda que lo detectó.\n"
        "• Dimensiones de Caja (bw, bh) y Desbordamiento: A diferencia del centro, el ancho y el alto de la moto NO están limitados al tamaño de la celda.\n"
        "  Una moto en primer plano puede tener un ancho de 110 píxeles sobre una celda de 80 píxeles (bw = 1.37 celdas). Las dimensiones se predicen\n"
        "  mediante una función exponencial respecto a factores de escala (anchors o strides):  bw = pw · exp(tw)  y  bh = ph · exp(th).\n"
        "• El Hiperparámetro de Tamaño de Grilla: Si la grilla es demasiado gruesa (ej. 4×4), dos motos cercanas caerían en la misma celda, provocando\n"
        "  colisión. Al refinar la grilla a 16×9 (o a niveles multiescala de 160×90), cada moto posee su propia celda exclusiva garantizada."
    )
    ax.text(0.06, 0.215, t_local, color='#1e293b', fontsize=8.2, va='top', linespacing=1.35)

    guardar_pagina(fig, pdf, 6)

# =========================================================================
# PÁGINA 7: GRILLAS MULTIESCALA EN YOLO26s (P3, P4, P5)
# =========================================================================
def pagina_7(pdf):
    fig, ax = crear_lienzo("6. Grillas Multiescala: De YOLOv1 a YOLO26s", 
                           "Pirámides de características (FPN / PANet) y cabezas de detección multirresolución", 7)

    # Explicación conceptual multiescala
    dibujar_tarjeta(ax, 0.04, 0.63, 0.92, 0.23, bg_color='#f8fafc', border_color='#cbd5e1')
    ax.text(0.06, 0.84, 'LIMITACIONES DE LA GRILLA ÚNICA Y LA SOLUCIÓN DE PIRÁMIDE DE CARACTERÍSTICAS', color='#0f172a', fontsize=11, fontweight='bold')
    
    t_multi = (
        "En el YOLOv1 original (2016), existía una única grilla rígida de 7 × 7 celdas. Esto causaba graves deficiencias para detectar objetos pequeños\n"
        "o agrupados. Las versiones modernas, incluyendo el modelo YOLO26s utilizado en nuestro proyecto, resuelven esto implementando una\n"
        "red piramidal de características (Feature Pyramid Network - FPN) combinada con una red de agregación de rutas (PANet).\n\n"
        "En una imagen de entrada de 1280 × 720 píxeles, YOLO26s no genera una, sino TRES GRILLAS SIMULTÁNEAS a diferentes niveles de profundidad:\n\n"
        "1. Nivel P3 (Stride 8, Grilla 160 × 90 = 14,400 celdas): Cada celda representa un parche diminuto de 8 × 8 píxeles. Es el nivel encargado\n"
        "   de detectar motos muy lejanas y pequeñas (24 a 50 px de altura) en el fondo del lote (módulos Doble 5 y Doble 6).\n"
        "2. Nivel P4 (Stride 16, Grilla 80 × 45 = 3,600 celdas): Cada celda cubre 16 × 16 px. Especializado en motos a distancia intermedia (pasillos 2 a 4).\n"
        "3. Nivel P5 (Stride 32, Grilla 40 × 22 = 880 celdas): Cada celda cubre 32 × 32 px con campo receptivo amplio. Detecta motos grandes en primer plano."
    )
    ax.text(0.06, 0.815, t_multi, color='#334155', fontsize=8.3, va='top', linespacing=1.3)

    # Insertar Figura 6
    insertar_imagen(fig, 'docs/yolo_explicado_img/fig6_grillas_multiescala.png', 0.04, 0.28, 0.92, 0.33,
                    'Figura 6: Las tres grillas multiescala de YOLO26s aplicadas a la Cámara A: P3 (Stride 8), P4 (Stride 16) y P5 (Stride 32)')

    # Tarjeta inferior: Tensor de salida y cabezas desacopladas
    dibujar_tarjeta(ax, 0.04, 0.06, 0.92, 0.20, bg_color='#eff6ff', border_color='#bfdbfe')
    ax.text(0.06, 0.24, 'EL TENSOR DE SALIDA Y LAS CABEZAS DESACOPLADAS (DECOUPLED HEADS)', color='#1e40af', fontsize=10.5, fontweight='bold')
    
    t_tensor = (
        "• Dimensión Total del Espacio de Búsqueda: Sumando los tres niveles de grilla, el modelo evalúa: 14,400 (P3) + 3,600 (P4) + 880 (P5) = 18,880 celdas\n"
        "  predictivas independientes en cada cuadro de video, garantizando una cobertura espacial del 100% sin puntos ciegos.\n"
        "• Cabezas Desacopladas (Decoupled Detection Heads): A diferencia de versiones antiguas donde un solo tensor compartía la regresión y la\n"
        "  clasificación, YOLO26s bifurca las ramas finales: una rama de convoluciones se especializa en la regresión de bordes (Box Loss / DFL)\n"
        "  y otra rama independiente se especializa en la probabilidad de clase (Cls Loss / BCE). Esto acelera la convergencia y evita interferencias.\n"
        "• Arquitectura Anchor-Free: YOLO26s no requiere cajas de anclaje predefinidas (anchors). Predice directamente la distancia desde el centro\n"
        "  de la celda a los 4 bordes de la moto (top, bottom, left, right), adaptándose con total fluidez a motos inclinadas o con pata lateral."
    )
    ax.text(0.06, 0.215, t_tensor, color='#1e293b', fontsize=8.2, va='top', linespacing=1.35)

    guardar_pagina(fig, pdf, 7)

# =========================================================================
# PÁGINA 8: GENERACIÓN DEL DATASET SINTÉTICO EN UNREAL ENGINE 5.8
# =========================================================================
def pagina_8(pdf):
    fig, ax = crear_lienzo("7. Generación de Datos Sintéticos en Unreal Engine 5.8", 
                           "Simulación física fotorrealista y modelado de degradación de sensores para cerrar el sim-to-real gap", 8)

    # Explicación conceptual del dataset
    dibujar_tarjeta(ax, 0.04, 0.63, 0.92, 0.23, bg_color='#f8fafc', border_color='#cbd5e1')
    ax.text(0.06, 0.84, 'POR QUÉ DATOS SINTÉTICOS: DE LA CARENCIA DE CÁMARAS AL GEMELO DIGITAL', color='#0f172a', fontsize=11, fontweight='bold')
    
    t_syn = (
        "El entrenamiento supervisado de redes neuronales profundas demanda miles de imágenes anotadas con gran precisión. En este proyecto\n"
        "universitario, la falta de acceso a las grabaciones del circuito cerrado obligó a una solución innovadora: crear un gemelo digital\n"
        "del parqueadero en Unreal Engine 5.8 (renderizado en tiempo real con Nanite y materiales PBR) para generar 3,000 imágenes sintéticas.\n\n"
        "PILICAR DE ROBUSTEZ FOTORREALISTA EN LA GENERACIÓN:\n"
        "• 11 Modelos 3D de Motos Reales: AKT TT DS 200, Bajaj Pulsar 135, Yamaha DT 125, Naked 125cc, Honda NXR Bros, scooters, etc.\n"
        "  Cada modelo posee su escala real, masa visual y colores de fábrica, con rotación física de inclinación por pata lateral (7° a 12°).\n"
        "• Simulación Astronómica del Sol en Florencia, Caquetá: Algoritmo solar NOAA calibrado para latitud 1.61° N y longitud -75.61° W.\n"
        "• Dinámica Atmosférica y Climas: Día soleado, niebla matutina, nubes densas y lluvia torrencial con partículas Niagara (NS_Lluvia) y charcos.\n"
        "• Escenario Completo: Caseta de vigilancia, 196 topes de concreto, 218 líneas amarillas, 180 plantas autóctonas, árboles y postes de luz."
    )
    ax.text(0.06, 0.815, t_syn, color='#334155', fontsize=8.3, va='top', linespacing=1.3)

    # Insertar Figura 7
    insertar_imagen(fig, 'docs/yolo_explicado_img/fig7_condiciones.png', 0.04, 0.28, 0.92, 0.33,
                    'Figura 7: Variabilidad extrema del dataset sintético: Día soleado, Lluvia con charcos, Transición atardecer y Noche con reflectores')

    # Tarjeta inferior: Aspecto de cámara y anotación automática
    dibujar_tarjeta(ax, 0.04, 0.06, 0.92, 0.20, bg_color='#fdf4ff', border_color='#f0abfc')
    ax.text(0.06, 0.24, 'MODELADO DE ASPECTO DE CÁMARA (pipeline/aspecto_camara.py) Y ANOTACIÓN 3D', color='#701a75', fontsize=10.5, fontweight='bold')
    
    t_opt = (
        "• El 'Sim-to-Real Gap': Si se entrena una red con imágenes sintéticas prístinas de videojuego, fallará en cámaras reales. Por ello, se diseñó\n"
        "  el módulo aspecto_camara.py, que inyecta en cada captura las imperfecciones de una cámara de vigilancia real:\n"
        "  (1) Distorsión de barril gran angular fija por cámara (k1 de -0.10 a -0.14), (2) Desenfoque óptico (0.45 a 1.0 px), (3) Ruido cromático ISO,\n"
        "  (4) Viñeteado perimetral, (5) Manchas estáticas en el cristal, (6) Gotas de agua durante lluvia y (7) Compresión JPEG en dos pasadas.\n"
        "• Anotación Geométrica Exacta (anotacion.py): En lugar de anotar a mano con miles de horas de error humano, el sistema proyecta en 2D\n"
        "  los vértices 3D de cada malla de moto usando la matriz intrínseca y extrínseca calibrada de cada cámara. Mediante un búfer de Stencil,\n"
        "  se mide el porcentaje de oclusión real y se descartan motos tapadas o que caigan fuera del campo visual útil."
    )
    ax.text(0.06, 0.215, t_opt, color='#1e293b', fontsize=8.2, va='top', linespacing=1.35)

    guardar_pagina(fig, pdf, 8)

# =========================================================================
# PÁGINA 9: ENTRENAMIENTO Y RESULTADOS EXPERIMENTALES
# =========================================================================
def pagina_9(pdf):
    fig, ax = crear_lienzo("8. Entrenamiento y Resultados Experimentales", 
                           "Convergencia de funciones de pérdida, matriz de confusión y desglose de métricas por condición", 9)

    # Insertar gráficas reales de entrenamiento de runs/motos/final/
    insertar_imagen(fig, 'runs/motos/final/results.png', 0.04, 0.58, 0.58, 0.28, 'Curvas de Entrenamiento (40 Épocas, Batch 3, 1280 px)')
    insertar_imagen(fig, 'runs/motos/final/confusion_matrix.png', 0.64, 0.58, 0.32, 0.28, 'Matriz de Confusión (Test Set)')

    # Tarjeta de tabla de métricas cuantitativas
    dibujar_tarjeta(ax, 0.04, 0.28, 0.92, 0.28, bg_color='#f8fafc', border_color='#cbd5e1')
    ax.text(0.06, 0.535, 'TABLA DE MÉTRICAS CONSOLIDADAS EN PRUEBA (runs/motos/final/evaluacion.json)', color='#0f172a', fontsize=10.5, fontweight='bold')

    # Dibujar tabla
    filas = [
        ("Condición / Cámara", "Imágenes", "mAP50", "mAP50-95", "Precisión", "Recall"),
        ("CONJUNTO GLOBAL (Test)", "300", "0.987", "0.843", "0.955", "0.954"),
        ("Día (Luz solar directa)", "171", "0.990", "0.855", "0.961", "0.965"),
        ("Transición (Amanecer / Atardecer)", "36", "0.989", "0.846", "0.961", "0.959"),
        ("Lluvia (Gotas y charcos)", "63", "0.982", "0.813", "0.948", "0.939"),
        ("Noche (Farolas y reflectores)", "93", "0.980", "0.811", "0.940", "0.938"),
        ("Cámara A (Norte / Caseta)", "100", "0.984", "0.812", "0.951", "0.940"),
        ("Cámara B (Sur / Entrada)", "100", "0.992", "0.864", "0.975", "0.968"),
        ("Cámara C (Este / Fondo)", "100", "0.984", "0.849", "0.940", "0.948")
    ]
    
    y_t = 0.505
    for idx, fila in enumerate(filas):
        bg = '#e2e8f0' if idx == 0 else ('#f1f5f9' if idx == 1 else ('#ffffff' if idx % 2 == 0 else '#f8fafc'))
        fw = 'bold' if idx in (0, 1) else 'normal'
        col_txt = '#0f172a' if idx in (0, 1) else '#334155'
        
        # Fondo fila
        rect_row = patches.Rectangle((0.06, y_t - 0.018), 0.88, 0.022, facecolor=bg, edgecolor='#cbd5e1', lw=0.5)
        ax.add_patch(rect_row)
        
        # Columnas
        ax.text(0.08, y_t - 0.007, fila[0], fontsize=8, fontweight=fw, color=col_txt, va='center')
        ax.text(0.44, y_t - 0.007, fila[1], fontsize=8, fontweight=fw, color=col_txt, va='center', ha='center')
        ax.text(0.56, y_t - 0.007, fila[2], fontsize=8, fontweight='bold' if idx > 0 else 'bold', 
                color='#16a34a' if idx > 0 else col_txt, va='center', ha='center')
        ax.text(0.68, y_t - 0.007, fila[3], fontsize=8, fontweight=fw, color=col_txt, va='center', ha='center')
        ax.text(0.79, y_t - 0.007, fila[4], fontsize=8, fontweight=fw, color=col_txt, va='center', ha='center')
        ax.text(0.89, y_t - 0.007, fila[5], fontsize=8, fontweight=fw, color=col_txt, va='center', ha='center')
        
        y_t -= 0.023

    # Tarjeta inferior: Análisis de errores y discusión técnica
    dibujar_tarjeta(ax, 0.04, 0.06, 0.92, 0.20, bg_color='#eff6ff', border_color='#bfdbfe')
    ax.text(0.06, 0.24, 'ANÁLISIS DE CONVERGENCIA Y DIAGNÓSTICO DE DESEMPEÑO', color='#1e40af', fontsize=10.5, fontweight='bold')
    
    t_diag = (
        "• Estabilidad del Entrenamiento: Durante 40 épocas a resolución 1280×1280 (batch 3 en GPU RTX 4060 a 72 °C), las funciones de pérdida\n"
        "  (train/box_loss, train/cls_loss y train/dfl_loss) mostraron un descenso suave y sostenido sin sobreajuste (overfitting).\n"
        "• Comportamiento Nocturno: El mAP50 nocturno (0.980) y mAP50-95 (0.811) reflejan el mayor desafío del sistema. Las pérdidas de detección\n"
        "  se concentraron en motos lejanas (recall del 86% entre 24 y 40 px) debido a las zonas de sombra profunda fuera del alcance de los reflectores.\n"
        "• Excelencia en Cámara B: La Cámara B obtuvo el mejor rendimiento global (mAP50 de 0.992 y mAP50-95 de 0.864) gracias a su ángulo de visión\n"
        "  favorable hacia los pasillos dobles centrales y menor oclusión foliar de árboles circundantes.\n"
        "• Falsos Positivos Intencionales: Aproximadamente el 45% de las detecciones catalogadas como falsos positivos corresponden a motos que\n"
        "  sí existen físicamente en la escena pero fueron descartadas de la anotación por visibilidad menor al 15% (filtro estricto de visibilidad)."
    )
    ax.text(0.06, 0.215, t_diag, color='#1e293b', fontsize=8.2, va='top', linespacing=1.35)

    guardar_pagina(fig, pdf, 9)

# =========================================================================
# PÁGINA 10: INFERENCIA EN TIEMPO REAL Y SISTEMA DE PUESTOS LIBRES
# =========================================================================
def pagina_10(pdf):
    fig, ax = crear_lienzo("9. Inferencia en Tiempo Real y Sistema de Puestos Libres", 
                           "De la detección de bounding boxes a la clasificación de ocupación en 340 puestos (Fases 7 y 8)", 10)

    # Explicación del sistema de puestos
    dibujar_tarjeta(ax, 0.04, 0.63, 0.92, 0.23, bg_color='#f8fafc', border_color='#cbd5e1')
    ax.text(0.06, 0.84, 'EL OBJETIVO FINAL: TRADUCIR DETECCIONES EN CONTEO Y MAPA DE DISPONIBILIDAD', color='#0f172a', fontsize=11, fontweight='bold')
    
    t_puestos = (
        "El detector YOLO es la base sensorial del proyecto, pero el objetivo final es responder: ¿Cuántos puestos hay libres, dónde están\n"
        "y cuántas motos hay en todo momento? El módulo pipeline/puestos.py resuelve esto mediante una elegante arquitectura de 4 fases:\n\n"
        "1. Proyección Geométrica Calibrada: Cada uno de los 340 puestos 3D de Unreal se proyecta al plano 2D de las Cámaras A, B y C mediante\n"
        "   la calibración intrínseca de lentes (CAMARAS y LENTES), definiendo la 'caja esperada' que ocuparía una moto estándar aparcada en él.\n"
        "2. Alineación Dinámica de Cámara (Vista.alinear): La vibración o el viento pueden desajustar levemente la pose de la cámara física.\n"
        "   El sistema busca el pitch y yaw óptimos que maximicen el solapamiento entre cajas esperadas y detecciones YOLO (eleva el acierto de 90.6% a 96.3%).\n"
        "3. Extracción de Rasgos y Fusión Multicámara: Cada cámara mide coincidencia IoU, confianza YOLO, oclusión por árboles y nivel de luz.\n"
        "   Una regresión logística fusiona la información de las 3 cámaras ponderando cuál tiene mejor línea visual hacia ese puesto específico.\n"
        "4. Clasificación en 3 Estados: Libre (Probabilidad <= 0.20 y con luz), Ocupado (Probabilidad >= 0.80) y Sin Confirmar (0.20 < P < 0.80)."
    )
    ax.text(0.06, 0.815, t_puestos, color='#334155', fontsize=8.3, va='top', linespacing=1.3)

    # Insertar Figura 8
    insertar_imagen(fig, 'docs/yolo_explicado_img/fig8_puestos_mapa.png', 0.04, 0.28, 0.92, 0.33,
                    'Figura 8: Inferencia en tiempo real sobre Cámara B y Mapa Cenital de Disponibilidad (340 puestos, Verde=Libre, Rojo=Ocupado)')

    # Tarjeta inferior: Métricas del sistema en vivo
    dibujar_tarjeta(ax, 0.04, 0.06, 0.92, 0.20, bg_color='#f0fdf4', border_color='#86efac')
    ax.text(0.06, 0.24, 'RENDIMIENTO DEL SISTEMA DE MONITOREO DE PUESTOS EN PRUEBA (runs/puestos/evaluacion_test.json)', color='#14532d', fontsize=10.5, fontweight='bold')
    
    t_rend_puestos = (
        "• Acierto Forzado en 340 Puestos: Obligado a clasificar binariamente (umbral P >= 0.5), el sistema acierta el 96.34% de los puestos del lote.\n"
        "• Confiabilidad con Tres Estados: Al habilitar el estado 'sin confirmar' (6.75% de casos ambiguos), el sistema alcanza una certeza del:\n"
        "  - 98.53% de precisión cuando dictamina que un puesto está LIBRE.\n"
        "  - 98.34% de precisión cuando dictamina que un puesto está OCUPADO.\n"
        "• Error Medio Absoluto: El error medio en el conteo total de puestos libres es de apenas 4.2 puestos sobre 340 (p90 de 9.0 puestos).\n"
        "• Tiempo de Inferencia y Despliegue: El ciclo de captura, inferencia YOLO sobre las 3 cámaras y cálculo de puestos tarda ~0.27 segundos\n"
        "  en la GPU RTX 4060, permitiendo actualizar el mapa interactivo y el panel de demostración cada 2 segundos sin latencia perceptible."
    )
    ax.text(0.06, 0.215, t_rend_puestos, color='#1e293b', fontsize=8.2, va='top', linespacing=1.35)

    guardar_pagina(fig, pdf, 10)

# =========================================================================
# PÁGINA 11: CONCLUSIONES Y SÍNTESIS COMPARATIVA
# =========================================================================
def pagina_11(pdf):
    fig, ax = crear_lienzo("10. Conclusiones y Síntesis Teórico-Práctica", 
                           "Comparativa conceptual directa (Codificando Bits vs ParqueaderoMotos) y lecciones aprendidas", 11)

    # Tarjeta de tabla comparativa
    dibujar_tarjeta(ax, 0.04, 0.54, 0.92, 0.32, bg_color='#f8fafc', border_color='#cbd5e1')
    ax.text(0.06, 0.84, 'SÍNTESIS COMPARATIVA: TEORÍA DE CODIFICANDO BITS VS IMPLEMENTACIÓN EN NUESTRO PROYECTO', color='#0f172a', fontsize=10.5, fontweight='bold')

    comparativa = [
        ("Concepto Teórico (Codificando Bits)", "Teoría General del Video", "Implementación en ParqueaderoMotos"),
        ("Tipo de Problema", "Clasificación vs Localización vs Detección", "Detección de Objetos en CCTV (clase 'moto')"),
        ("Vector de Predicción", "y = [p_c, bx, by, bw, bh, c1, c2]^T (7 elem)", "y = [p_c, bx, by, bw, bh, c0]^T (6 elem, c0='moto')"),
        ("Normalización Espacial", "bx, by, bw, bh en [0, 1] respecto a imagen", "Normalizado a 1280×720 px, con distorsión de lente k1"),
        ("Métrica IoU", "Área(Intersección) / Área(Unión)", "Evaluado en mAP50 (0.987) y mAP50-95 (0.843); CIoU Loss"),
        ("Supresión de No Máximos", "Limpieza con p_c > 0.6 e IoU > 0.5", "NMS con iou=0.70 y conf=0.25 (preserva motos contiguas a 1m)"),
        ("Principio de Grilla S×S", "División en celdas, 1 pasada de red", "Grilla conceptual 16×9 y multiescala P3(160×90), P4, P5"),
        ("Regla del Centro", "Objeto asignado a la celda del CENTRO", "Regla estricta: sólo la celda del centro asigna p_c=1.0"),
        ("Objetos Superpuestos", "Concatenación de vectores en la celda", "Manejo multiescala Anchor-Free en PANet / FPN"),
        ("Generación de Dataset", "Miles de fotos anotadas a mano", "3,000 imágenes sintéticas fotorrealistas en UE 5.8 con Stencil 3D"),
        ("Aplicación Práctica", "Detección aislada de cajas", "Monitoreo de 340 puestos libres por regresión multicámara")
    ]

    y_c = 0.81
    for idx, (c_teo, c_vid, c_proy) in enumerate(comparativa):
        bg = '#e2e8f0' if idx == 0 else ('#ffffff' if idx % 2 == 0 else '#f8fafc')
        fw = 'bold' if idx == 0 else 'normal'
        col_txt = '#0f172a' if idx == 0 else '#334155'
        
        rect_row = patches.Rectangle((0.06, y_c - 0.019), 0.88, 0.021, facecolor=bg, edgecolor='#cbd5e1', lw=0.5)
        ax.add_patch(rect_row)
        
        ax.text(0.08, y_c - 0.008, c_teo, fontsize=7.2, fontweight=fw, color=col_txt, va='center')
        ax.text(0.38, y_c - 0.008, c_vid, fontsize=7.2, fontweight=fw, color=col_txt, va='center')
        ax.text(0.67, y_c - 0.008, c_proy, fontsize=7.2, fontweight='bold' if idx > 0 else 'bold', 
                color='#0284c7' if idx > 0 else col_txt, va='center')
        y_c -= 0.0225

    # Tarjeta de lecciones aprendidas
    dibujar_tarjeta(ax, 0.04, 0.06, 0.92, 0.46, bg_color='#eff6ff', border_color='#bfdbfe')
    ax.text(0.06, 0.50, 'CINCO LECCIONES CLAVE DE VISIÓN COMPUTACIONAL E INGENIERÍA DE MACHINE LEARNING', color='#1e40af', fontsize=11, fontweight='bold')
    
    t_lecciones = (
        "1. El Fotorrealismo Sintético Puede Reemplazar los Datos Reales Inaccesibles:\n"
        "   Frente a la negativa de acceso a los videos de seguridad universitarios, la construcción del gemelo digital en Unreal Engine 5.8 no fue\n"
        "   solo un sustituto, sino una ventaja superior: permitió simular climas extremos, lluvias, horarios nocturnos y variaciones de ocupación con\n"
        "   anotaciones geométricas de precisión matemática perfecta imposibles de igualar manualmente.\n\n"
        "2. El Modelado Óptico del Sensor es Indispensable para Cerrar el Sim-to-Real Gap:\n"
        "   Entrenar directamente sobre capturas 'perfectas' de un motor 3D genera modelos frágiles. La introducción de distorsión de barril gran angular,\n"
        "   desenfoque de lente, viñeta, ruido térmico y artefactos de compresión garantizó que la red aprenda características robustas e invariantes.\n\n"
        "3. La Regla del Centro y el Post-Procesamiento NMS Deciden el Éxito en Escenarios Densos:\n"
        "   En un parqueadero donde 340 motos están separadas por tan solo 100 cm, el ajuste del umbral de IoU en NMS (0.70) fue crítico: un valor\n"
        "   demasiado bajo borraba motos legítimas de puestos vecinos; un valor demasiado alto dejaba falsos duplicados en la misma moto.\n\n"
        "4. El Deep Learning Necesita Complementarse con Geometría Proyectiva:\n"
        "   YOLO por sí solo detecta cajas bidimensionales en píxeles. La verdadera inteligencia del sistema surge de combinar las detecciones con la\n"
        "   calibración de perspectiva 3D de los puestos y la alineación dinámica de cámara para absorber vibraciones del viento en los postes.\n\n"
        "5. Fusión Multicámara: La Solución Definitiva a la Oclusión Física:\n"
        "   Ninguna cámara individual puede ver los 340 puestos sin puntos ciegos (árboles, alero de caseta, oclusión mutua). La combinación estadística\n"
        "   mediante regresión logística entre las Cámaras A, B y C elevó la certeza a un 98.53% en puestos libres, logrando un sistema apto para producción."
    )
    ax.text(0.06, 0.475, t_lecciones, color='#1e293b', fontsize=8.2, va='top', linespacing=1.35)

    guardar_pagina(fig, pdf, 11)

def main():
    print("Iniciando generación de PDF y páginas PNG...")
    with PdfPages(PDF_SALIDA) as pdf:
        pagina_1(pdf)
        print("Página 1 lista.")
        pagina_2(pdf)
        print("Página 2 lista.")
        pagina_3(pdf)
        print("Página 3 lista.")
        pagina_4(pdf)
        print("Página 4 lista.")
        pagina_5(pdf)
        print("Página 5 lista.")
        pagina_6(pdf)
        print("Página 6 lista.")
        pagina_7(pdf)
        print("Página 7 lista.")
        pagina_8(pdf)
        print("Página 8 lista.")
        pagina_9(pdf)
        print("Página 9 lista.")
        pagina_10(pdf)
        print("Página 10 lista.")
        pagina_11(pdf)
        print("Página 11 lista.")
    print(f"¡PDF generado exitosamente en: {PDF_SALIDA.resolve()}!")

if __name__ == "__main__":
    main()
