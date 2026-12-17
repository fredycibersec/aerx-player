import sys
from pathlib import Path

# Los módulos de la app viven en la raíz del repo (no es un paquete).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
