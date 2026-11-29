"""Compilador por línea de comandos.

Termina con código 0 si compiló, 1 si el programa tiene errores y 2 si no se
pudo leer la entrada.
"""

import argparse
import sys
from pathlib import Path

from .compiler import compilar, escribir_salidas


def _leer_fuente(ruta: Path) -> str:
    datos = ruta.read_bytes()
    try:
        return datos.decode("utf-8-sig")
    except UnicodeDecodeError:  # archivos guardados como "ANSI" en Windows
        return datos.decode("cp1252", "replace")


def main(argv=None) -> int:
    args = argparse.ArgumentParser(
        prog="python -m pseudocompiler", description="Traduce pseudocódigo a Python y JavaScript.",
    )
    args.add_argument("entrada", type=Path, help="archivo .txt con el pseudocódigo")
    args.add_argument("-o", "--salida", type=Path, help="carpeta de salida (por defecto, la de la entrada)")
    opciones = args.parse_args(argv)

    try:
        fuente = _leer_fuente(opciones.entrada)
    except OSError as e:
        print(f"No se pudo leer '{opciones.entrada}': {e.strerror}", file=sys.stderr)
        return 2

    carpeta = opciones.salida or opciones.entrada.parent
    resultado = compilar(fuente)
    rutas = escribir_salidas(resultado, carpeta, opciones.entrada.stem, opciones.entrada.name)
    print(f"Reporte de errores: {rutas[0]}")
    if not resultado.exito:
        print(f"{len(resultado.errores)} error(es): no se generó código.")
        return 1
    print(f"Código Python: {rutas[1]}")
    print(f"Código JavaScript: {rutas[2]}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
