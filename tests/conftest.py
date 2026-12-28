import sys
from pathlib import Path

# El paquete aerx/ vive en la raíz del repo.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Los tests comparan textos en el idioma original, sea cual sea el del sistema.
import os  # noqa: E402

os.environ['AERX_LANGUAGE'] = 'es'
