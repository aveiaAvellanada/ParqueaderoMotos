# Créditos y licencias de los recursos externos

Los archivos fuente se descargan a `Recursos/` (fuera de git) con `Scripts/descargar_recursos.py`; en `Content/` solo
están las texturas ya importadas.

## Texturas

| Recurso | Autor | Fuente | Licencia | Uso en el proyecto |
|---|---|---|---|---|
| Concrete Floor Painted | Rob Tuytel | [Poly Haven](https://polyhaven.com/a/concrete_floor_painted) | CC0 | Máscara de desgaste de la pintura amarilla (`T_Desgaste_Pintura`) |
| Concrete046 | ambientCG | [ambientCG](https://ambientcg.com/view?id=Concrete046) | CC0 | Costados de los topes (`T_TopeConcreto_*`) |
| Paint006 | ambientCG | [ambientCG](https://ambientcg.com/view?id=Paint006) | CC0 | Detalle, normal y rugosidad de la pintura (`T_Pintura_*`) |
| Gravel Embedded Concrete | Charlotte Baglioni | [Poly Haven](https://polyhaven.com/a/gravel_embedded_concrete) | CC0 | Descargada y probada; no se usa (su granulado no se parece al concreto real) |

Texturas propias, sacadas de la foto del parqueadero real (`docs/referencias/`):

- `T_Concreto_*`: concreto sintetizado por `Scripts/generar_textura_concreto.py` con el color, la densidad y el tamaño
  de poros medidos en la foto.
- `T_Tope_Foto`: recorte de la foto de un tope (cara superior de los topes).

## Modelos de moto

Pendiente: los modelos reales elegidos (CC-BY, Sketchfab) se registrarán aquí con su autor y enlace, como exige
la licencia CC-BY, cuando se descarguen.
