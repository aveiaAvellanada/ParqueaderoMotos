# Transcripción Completa: YOLO (detección de objetos) ¡EXPLICADO!

## Introducción

Un tipo de aplicación muy común en la visión por computador es lo que se conoce como la detección de objetos. Y YOLO es tal vez el algoritmo más usado en la actualidad para realizar este tipo de tarea. Así que en este video les voy a explicar todos los detalles de cómo funciona este algoritmo, comenzando con lo esencial, como es entendiendo qué es la detección de objetos hasta llegar a los detalles de ver cómo se entrena la red convolucional usada por este algoritmo para generar las predicciones, es decir, para detectar los objetos. Así que sin más preámbulos, comencemos.

Pero antes de comenzar, los invito a visitar codificandobits.com en donde encontrarán la academia online con cursos de inteligencia artificial, ciencia de datos y machine learning que les permitirán construir su carrera en estas áreas y todo por una suscripción mensual de tan solo $10. Además, se podrán poner en contacto conmigo si están interesados en asesorías para el desarrollo de proyectos o cursos de formación personalizada. Así que listo, comencemos.

## Clasificación, Localización y Detección de Objetos

Muy bien. Para entender qué es y cómo funciona YOLO, tenemos que comenzar entendiendo los elementos básicos de este algoritmo uno a uno. Así que precisamente comencemos entendiendo qué es la detección de objetos y cómo se codifica numéricamente la información de los objetos que queremos detectar.

Muy bien, comencemos entendiendo estos tres conceptos muy muy sencillos que son la clasificación, la localización y la detección de objetos que están muy relacionados pero tienen ligeras diferencias que es clave que entendamos desde ya.

Hablemos de la clasificación. Entonces, supongamos que tenemos un modelo. Generalmente los modelos usados para clasificar y para localizar objetos en imágenes y para hacer la detección de objetos son las redes convolucionales. De las redes convolucionales hay una serie de videos que les voy a dejar acá enlazados en la parte de arriba del video, pero la idea es que cuando vamos a hacer la clasificación, pues simplemente al modelo le introducimos una imagen. Por ejemplo, esta imagen contiene una silla y lo que nos interesa es que el modelo le asigne una categoría a esa imagen, por ejemplo, la categoría silla. Así que la idea de la clasificación es asignar una categoría a la imagen.

Si vamos un poco más allá y hablamos de la localización, en el caso de la localización la idea es que el modelo acepte la imagen, pero a la salida nos tiene que entregar dos elementos. El primero de ellos nos tiene que indicar que lo que hay en la imagen es una silla, pero lo importante acá de la localización es que nos tiene que indicar en qué región de la imagen se encuentra ubicada la silla. Acá yo la he enmarcado con un recuadro de color fucsia, pero la idea es que tiene que detectar lo que se conoce como un *bounding box*, como una caja que enmarca la ubicación exacta del objeto, además de la categoría del objeto que es la silla. Eso sería la localización.

Y la detección de objetos va un paso más allá y es que en la imagen de entrada podemos tener no solo una categoría o un tipo de objeto, sino que podemos tener múltiples objetos. Entonces, la idea de la detección es que a la salida nos tiene que entregar la categoría a la que pertenece cada objeto y la ubicación exacta de cada uno de esos objetos. Es decir, nos va a entregar a la salida el sistema de detección múltiples *bounding boxes* y cada uno indicando el tipo de objeto que contiene esa caja. Y esto es precisamente lo que hace YOLO. Lo que hace YOLO es una tarea de detección de objetos.

## Codificación Numérica del Bounding Box (Vector de Predicciones)

Ahora bien, ¿qué es lo que sucede? Que las redes convolucionales, en este caso las que vamos a usar para detectar objetos, realmente a la salida no nos van a entregar una imagen como esta, es decir, una imagen con el recuadro dibujado y la categoría del objeto. Realmente lo que entregan es esta información codificada como un vector, un listado de valores numéricos.

Entonces, ¿qué contiene ese listado de valores numéricos que es la codificación del *bounding box*? Va a contener un total de siete elementos. Ese vector lo vamos a llamar $y$.

1. El primer elemento de ese vector, $p_c$ (o $p_r$), nos indica la probabilidad de que haya o no un objeto en la imagen, un objeto de interés. Obviamente en esta imagen, por ejemplo, tenemos varios objetos: tenemos árboles, tenemos el césped, tenemos la silla; pero el objeto de interés en nuestro caso es, por ejemplo, la silla. Entonces, cuando hablamos de esa probabilidad es un valor entre 0 y 1. Si ese valor es muy cercano a cero, quiere decir que probablemente en esa imagen no hay objetos de interés. Y si el valor es muy cercano a uno, quiere decir que ahí tendremos un objeto de interés. Por ejemplo, en este caso de un solo objeto, pues vamos a codificar ese valor con un 1, lo que nos indica que hay precisamente un objeto.
2. Luego, los dos elementos que aparecen en este vector, $b_x$ y $b_y$, son las coordenadas del centro del *bounding box* normalizadas. Acá tenemos del lado izquierdo la silla y el punto central es exactamente la mitad de ese *bounding box*. Entonces, ese *bounding box* se codifica como unas coordenadas con respecto a ¿qué? A la imagen total, pero esas coordenadas están normalizadas. ¿Qué quiere decir eso? Que si por ejemplo yo enmarco la imagen en un eje X que vemos arriba (el horizontal) y el eje Y vertical que vemos del lado izquierdo de la imagen, el origen de la imagen en la parte superior izquierda es la coordenada $(0,0)$ y el extremo inferior derecho de la imagen es la coordenada $(1,1)$. Quiere decir que el tamaño de la imagen está normalizado: su ancho será igual a 1, su altura será igual a 1. Y todo esto se hace porque cuando entrenamos los modelos generalmente tenemos que hacer un escalamiento de los datos para que los datos, independientemente del tamaño de la imagen, pues tengamos un rango de valores limitado, por ejemplo de 0 a 1. De ese escalamiento yo hablo en detalle también en un video que les voy a dejar por acá arriba enlazado. Pero entonces enmarcamos la imagen, el ancho es 1, el alto de la imagen es 1 y con base en eso entonces definimos las coordenadas del centro con respecto a ese tamaño de la imagen. Es decir, que esas coordenadas $b_x$ y $b_y$ pues tienen que ser valores que tienen que estar siempre entre 0 y 1. Por ejemplo, en este caso 0.4 que es más o menos la coordenada en X y 0.5 la coordenada Y de ese centro.
3. Los otros dos elementos son el ancho y el alto del *bounding box*, $b_w$ y $b_h$. Y ese ancho y alto de esa caja pues también están normalizados con respecto al ancho y el alto de la imagen. Es decir, que si el ancho y el alto están normalizados a 1, pues ese ancho y alto del *bounding box* también tienen que tener valores de mínimo 0 y máximo 1. Por ejemplo, en este caso el ancho es de más o menos 0.5, es decir, que el *bounding box* tiene un ancho que es más o menos la mitad del ancho de la imagen, y la altura $b_h$ es de 0.7 con respecto a la altura de la imagen original.
4. Y los dos últimos elementos codifican la clase del objeto. Entonces, lo que decíamos hace un momento es que en la detección yo quiero encontrar múltiples objetos. En este caso tenemos una silla, pero en un problema real podemos tener múltiples objetos. Supongamos que tenemos dos tipos de objetos por detectar: en la aplicación que estamos desarrollando nos interesa detectar dos tipos de objetos, objeto tipo silla y objeto tipo mesa. Como son dos tipos de objetos, pues vamos a usar dos números para codificar la clase del objeto. Esos números los llamamos $c_1$ y $c_2$ en este vector $y$. Si tuviésemos no dos objetos sino 100 objetos para detectar, pues tendríamos 100 valores tipo $c$, desde $c_1$ hasta $c_{100}$ para hacer esa codificación. ¿Y cómo se hace la codificación? Por ejemplo, si en este caso tenemos una silla, pues el primer elemento se codifica con un 1 y el otro elemento se codifica con un 0. Si en lugar de una silla tuviéramos una mesa, pues la codificación sería 0 y 1.

¿Y qué pasa si en la imagen que estamos procesando no tenemos ningún objeto de interés que queramos detectar? Por ejemplo, si estamos buscando sillas y mesas y tenemos esta imagen, pues esta imagen no contiene un objeto de interés, pero también tenemos que hacer la codificación. ¿Cómo se hace la codificación? El vector va a tener la misma cantidad de elementos, pero acá el único que entra en juego y que es relevante es el primer elemento $p_r$, que recordemos nos indica la probabilidad de que la imagen contenga o no un objeto. Si cuando tenía un objeto de interés etiquetamos este elemento con un valor de 1, pues ahora lo vamos a etiquetar con un valor de 0. El cero nos indica precisamente que en esa imagen no hay un objeto de interés. Y todos los demás elementos (yo ubiqué un guion ahí), pues realmente no nos interesan sus valores porque ya con este cero no se hará un procesamiento posterior sobre ese vector ya que sabemos que no contiene ningún elemento de interés. Entonces, estos elementos adicionales podrían tener valores de cero o cualquier valor, pero realmente lo que nos interesa es ese primer valor de ese vector de predicciones.

## Operaciones Clave en YOLO

Perfecto, ya tenemos claro qué es la detección de objetos, qué son los *bounding boxes* y cómo se codifica numéricamente esta información usando precisamente vectores. Y ahora la idea es entender algunas operaciones que, como veremos en un momento cuando hablemos en detalle de YOLO, son usadas por este algoritmo al momento de realizar la detección de objetos.

### Intersección sobre Unión (IoU - Intersection over Union)

Comencemos hablando de este primer concepto muy muy sencillo que es la intersección sobre unión (*Intersection over Union*).

Entonces tenemos del lado izquierdo nuestra imagen y acá yo he dibujado el *bounding box* ideal, es decir, el que nosotros como seres humanos demarcaríamos como la localización del objeto. Pero resulta que los modelos de deep learning no son totalmente precisos, entonces no van a generar predicciones o *bounding boxes* exactamente como nosotros lo esperamos. Es decir, que por ejemplo, si tenemos este *bounding box* ideal, cuando se genera la predicción, posiblemente el modelo nos genera este *bounding box* de color amarillo. Ese es el *bounding box* predicho.

Entonces, acá la idea es cuantificar, es decir, ponerle un número a qué tanto se parece la predicción que está generando el modelo (la caja de color amarillo) a la referencia que tenemos (el *bounding box* ideal en color fucsia). ¿Cómo se cuantifica ese grado de similitud de la predicción con el valor ideal? Pues se cuantifica primero calculando la intersección entre estos dos *bounding boxes*.

Si se calcula la intersección entre las dos cajas, tenemos la intersección que tiene un área determinada, un tamaño. Y si luego tomamos las dos cajas y hacemos la unión de esos dos objetos, tenemos la unión que tiene un área determinada. ¿Y entonces, qué es la intersección sobre la unión? Pues la intersección sobre la unión es calcular el área de la intersección de los dos *bounding boxes* (el ideal y el predicho) sobre la unión de esos dos *bounding boxes*:

$$\text{IoU} = \frac{\text{Área de Intersección}}{\text{Área de Unión}}$$

Y ese IoU, por ejemplo, en este caso nos da un valor de 0.8.

¿El valor mínimo cuál puede ser? Tenemos una situación donde la predicción es pésima: tenemos el *bounding box* ideal en fucsia y el *bounding box* predicho en amarillo, no coinciden y por tanto la intersección es cero porque no hay puntos de coincidencia entre esas dos cajas, y la unión pues serán los dos objetos por aparte. Como la intersección es cero, al hacer la división vamos a tener una intersección sobre unión exactamente igual a 0. Este sería el peor de los casos, que nos está diciendo que la predicción no coincide para nada con el valor ideal de ese *bounding box*.

Y tenemos del otro lado entonces una predicción perfecta: están superpuestos los dos *bounding boxes*, no se diferencia el uno del otro y por tanto la intersección y la unión son exactamente iguales, luego la intersección sobre unión es exactamente igual a 1. Esta sería la situación ideal.

En la práctica no tendremos valores exactamente iguales a 0 o 1, sino que tendremos valores intermedios y entre más cercano a 1 sea ese valor, mejor será la predicción que está generando el modelo.

### Algoritmo de Supresión de No Máximos (Non-Max Suppression - NMS)

Ahora hablemos del algoritmo de supresión de no máximos, que en inglés se conoce como *Non-Max Suppression*.

Supongamos que tenemos esta situación: tenemos una predicción ideal con dos objetos tipo silla en la imagen y los *bounding boxes* que idealmente debería detectar el modelo. En la práctica, el modelo puede detectar por cada objeto no solo un *bounding box*, sino múltiples *bounding boxes*.

Acá la idea entonces es preguntarnos: ¿cómo hacemos una limpieza de ese exceso de *bounding boxes*? ¿Cómo eliminamos los *bounding boxes* irrelevantes y dejamos por cada objeto uno solo? Eso es lo que hace precisamente el algoritmo de supresión de no máximos.

Analicemos este funcionamiento para dos situaciones:

#### 1. Múltiples objetos de la misma categoría
Tenemos dos sillas de la misma categoría y cada una tiene múltiples *bounding boxes*. Veamos el paso a paso de este algoritmo:

Por cada objeto en la imagen tenemos un vector de predicciones con sus 7 elementos, donde el primero es la probabilidad $p_r$ de que haya un objeto. Gráficamente, cada *bounding box* tiene asociada una probabilidad. Por ejemplo, un *bounding box* en la parte inferior derecha tiene una probabilidad de 0.27, mientras que en la parte superior derecha tenemos uno con 0.92. Esa es la información relevante para hacer la limpieza: los de mayor probabilidad se preservan y los de menor probabilidad se eliminan.

- **Paso 1:** Eliminar los *bounding boxes* que tengan una probabilidad de objeto menor que un umbral determinado (por ejemplo, 0.6). Si alguno tiene una probabilidad menor a 0.6 (como el de 0.27), se elimina en este primer paso.
- **Paso 2:** Tomar de los *bounding boxes* restantes el que tenga la probabilidad más alta ($p_r$ más alto, por ejemplo, 0.92). Este se toma como una predicción confirmada y a partir de él se descartarán los *bounding boxes* redundantes.
- **Paso 3:** Calcular la intersección sobre unión (IoU) entre este *bounding box* seleccionado (0.92) y los *bounding boxes* restantes. Por ejemplo, un *bounding box* cercano de 0.81 tiene un IoU de 0.8 con respecto al de 0.92, mientras que otros pertenecientes a otro objeto tienen IoU de 0.2 o 0.
- **Paso 4:** Descartar los *bounding boxes* que superen cierto umbral de IoU (por ejemplo, 0.5). Como el de 0.81 supera ese umbral (IoU = 0.8), coincide mucho con la detección principal y se elimina por corresponder al mismo objeto.
- **Repetición:** Repetir los pasos 2 al 4 con los *bounding boxes* restantes. Tomamos el siguiente de mayor probabilidad (0.85), calculamos el IoU con el restante (0.78 que da IoU = 0.9) y eliminamos el redundante.

El algoritmo se detiene cuando no quedan más *bounding boxes* por evaluar, obteniendo así un único *bounding box* por cada objeto.

#### 2. Múltiples objetos y múltiples categorías
Si tenemos un sofá y una silla, ambos con múltiples *bounding boxes*, la limpieza se realiza independientemente por cada tipo de objeto. Tomamos los *bounding boxes* asociados únicamente a la silla (evaluando los coeficientes de categoría $c_1, c_2$), aplicamos *Non-Max Suppression* y dejamos un solo *bounding box*. Luego hacemos lo mismo para el sofá. Al final se combinan los resultados.

### Objetos Superpuestos

Otra situación importante es cuando tenemos objetos que se superponen (por ejemplo, una mesa y una silla que ocupan en buena parte la misma región de la imagen).

¿Cuál es la limitación? Que hasta ahora cada *bounding box* es un vector que codifica un solo objeto (los coeficientes de clase $c_1, c_2$ serían 1,0 para silla o 0,1 para mesa, pero no ambos simultáneamente).

¿Qué se hace para permitir la detección de dos objetos superpuestos? Se concatenan los vectores de predicción. El nuevo vector de predicciones tendrá el doble de tamaño:
- La primera mitad codifica el primer tipo de objeto (probabilidad, coordenadas $b_x, b_y$, dimensiones $b_w, b_h$ y clase).
- La segunda mitad codifica el segundo tipo de objeto de la misma manera.

Por ejemplo, la parte superior codifica la mesa ($p_r=1, b_x=0.4, b_y=0.4, b_w=0.6, b_h=0.8, c_1=1, c_2=0$) y la parte inferior codifica la silla superpuesta ($p_r=1, b_x=0.3, b_y=0.6, b_w=0.5, b_h=0.8, c_1=0, c_2=1$).

Si en la región hay solo un objeto y no dos superpuestos, en la segunda mitad la probabilidad $p_r$ se establece en 0 y el resto de los valores se ignoran.

## Algoritmo YOLO (You Only Look Once)

Así que en este punto ya tenemos todos los elementos que conforman el algoritmo YOLO.

### ¿Qué significa YOLO?

YOLO proviene de las siglas *You Only Look Once* ("Solo lo miras una vez").

Antes de YOLO, la detección de objetos se realizaba con **ventanas deslizantes** (*sliding windows*). Se tomaban bloques o ventanas de la imagen y se hacía un barrido pasando cada bloque múltiples veces en diferentes tamaños y formas para detectar objetos de distintas dimensiones. Esto requería múltiples pasadas, mayor tiempo de cómputo y recursos.

YOLO cambia esto al analizar la imagen por bloques, pero **una única vez**.

### Funcionamiento de la Detección en YOLO

1. Se crea una **grilla** (*grid*), dividiendo la imagen en pequeñas subimágenes o celdas (por ejemplo, de $S \times S$).
2. Se analiza cada celda una única vez, sin barridos repetidos ni ventanas de múltiples tamaños.
3. Esto reduce drásticamente los cálculos y hace que el procedimiento sea extremadamente rápido.

## Entrenamiento de la Red Convolucional en YOLO

Para entrenar la red convolucional de YOLO:

Supongamos que queremos detectar 3 tipos de objetos (silla, mesa, sofá) y permitir un máximo de 2 objetos superpuestos por celda.

1. Se recolectan miles de imágenes de entrenamiento.
2. Manualmente se realiza el etiquetado (*ground truth*): un ser humano marca los *bounding boxes* ideales y genera el vector de codificación.
3. El vector de predicción por celda tendrá una dimensión de $(5 + n) \times 2$ elementos (donde 5 corresponde a $p_r, b_x, b_y, b_w, b_h$, $n=3$ es el número de categorías y 2 es el número máximo de objetos superpuestos).

### Regla Clave de Asignación del Bounding Box
**Un *bounding box* se asigna a una celda única y exclusivamente si la celda contiene el CENTRO del *bounding box*.**

- Si una celda contiene parte de un objeto o de su caja pero **no** su centro, la celda se codifica como sin objeto ($p_r = 0$).
- Si la celda contiene el centro del *bounding box*:
  - $p_r = 1$.
  - Las coordenadas del centro ($b_x, b_y$) se normalizan **con respecto a la celda** (valores entre 0 y 1, donde el origen $(0,0)$ es la esquina superior izquierda de la celda).
  - El ancho y el alto ($b_w, b_h$) se calculan **con respecto a la totalidad de la imagen** (o como proporción del tamaño de la celda, pudiendo ser mayores a 1 si la caja se extiende más allá de la celda, por ejemplo $2.5$ de ancho y $2.4$ de alto).
  - La clase se codifica con un vector *one-hot* (por ejemplo, $0, 1, 0$ para mesa).

### Comparación según el Tamaño de la Grilla ($4 \times 4$ vs $3 \times 3$)

El tamaño de la grilla ($S \times S$) es un **hiperparámetro**.
- En una grilla de $4 \times 4$, si los centros de dos objetos caen en celdas distintas, cada celda se encarga de codificar su respectivo objeto.
- En una grilla de $3 \times 3$, si los centros de dos objetos (por ejemplo, una mesa y una silla) caen dentro de la **misma celda**, esta celda utilizará los dos bloques del vector concatenado para codificar ambos objetos simultáneamente.

### Estructura de Salida para el Entrenamiento

El volumen completo de salida para una imagen dividida en una grilla de $S \times S$ tendrá dimensiones:

$$S \times S \times [B \times (5 + n)]$$

Donde $S \times S$ es el tamaño de la grilla, $B$ es el número de *bounding boxes* por celda (por ejemplo, 2) y $n$ es el número de clases.

Se presenta la imagen $X_{\text{train}}$ a la entrada de la red convolucional y se entrena para predecir la matriz/volumen $Y_{\text{train}}$ correspondiente.

## Inferencia / Predicción con YOLO en la Práctica

En la práctica, generalmente se utiliza un modelo YOLO previamente entrenado en grandes conjuntos de datos. El proceso de predicción es:

1. Se descarga el modelo entrenado.
2. Se introduce una imagen de entrada y se define la grilla.
3. La red convolucional procesa la imagen en una sola pasada y genera el volumen de predicciones.
4. Debido a que la red genera múltiples *bounding boxes* por objeto, se aplica el algoritmo de **Supresión de No Máximos (NMS)** para limpiar las cajas redundantes y de baja probabilidad.
5. Se obtienen los *bounding boxes* finales limpios, con una única caja por objeto detectado.

## Conclusión

En esencia, YOLO toma la imagen, la divide en una grilla, analiza cada porción en una sola pasada y genera los *bounding boxes* con las categorías detectadas de forma rápida y precisa.

Aunque la primera versión de YOLO apareció en 2016, han surgido múltiples evoluciones que han mejorado su velocidad y precisión, convirtiéndolo en uno de los algoritmos más utilizados hoy en día para la detección de objetos tanto en imágenes como en secuencias de video.

***

*Transcripción basada en el audio explicativo de YOLO por Codificando Bits.*
