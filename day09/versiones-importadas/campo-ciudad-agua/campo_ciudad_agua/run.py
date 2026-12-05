"""Regenera el dataset, la auditoría y el mapa a partir de las fuentes cacheadas."""
from pathlib import Path
import subprocess,sys
ROOT=Path(__file__).resolve().parent
for name in ['descargar.py','preparar.py','dibujar.py']:
 subprocess.run([sys.executable,str(ROOT/'scripts'/name)],check=True)
