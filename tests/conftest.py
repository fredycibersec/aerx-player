import sys
from pathlib import Path

# El paquete aerx/ vive en la raíz del repo.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
