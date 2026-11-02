"""La escena de una ronda de la demostración: el plan que se aplica en Unreal y su verdad. No necesita Unreal."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
sys.path.insert(0, str(RAIZ / "pipeline"))
from clima import plan_clima  # noqa: E402
from generar_hojas import capas_hojas  # noqa: E402
from motos import modelos  # noqa: E402
from personas import plan_completo  # noqa: E402


def armado_base(semilla, ocupacion=None, hora=None, clima=None, fecha=None, catalogo=None):
    """Lo mismo que aplica capturar_dataset.py para esa semilla, con hora, clima u ocupación fijados."""
    catalogo = catalogo or modelos()
    escena, gente = plan_completo(semilla, ocupacion, catalogo)
    return dict(semilla=semilla, escena=escena, gente=gente, clima=plan_clima(semilla, hora, clima, fecha),
                hojas=capas_hojas(semilla), avisos=[])
