"""Orquestador del compilador: ejecuta las fases en orden y guarda el
resultado de cada una para mostrar el proceso en la interfaz.

Las tres fases de análisis se ejecutan siempre, para reportar en una sola
compilación los errores de todas ellas. El código solo se genera si no hubo
ningún error.
"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import ast_nodes, codegen, lexer, parser, semantic
from .errors import LEXICO, SEMANTICO, SINTACTICO, ErrorManager

FASES = [
    ("lexico", "ANÁLISIS LÉXICO", LEXICO),
    ("sintactico", "ANÁLISIS SINTÁCTICO", SINTACTICO),
    ("semantico", "ANÁLISIS SEMÁNTICO", SEMANTICO),
    ("sintesis", "GENERACIÓN DE CÓDIGO", None),
]


@dataclass
class ResultadoFase:
    clave: str
    titulo: str
    estado: str = "pendiente"       # pendiente | ok | error | omitida
    errores: list = field(default_factory=list)
    advertencias: list = field(default_factory=list)
    resumen: str = ""


@dataclass
class ResultadoCompilacion:
    fases: list
    tokens: list = field(default_factory=list)
    ast: object = None
    arbol: list = field(default_factory=list)
    tabla: object = None
    python: str = ""
    javascript: str = ""
    mapa_py: list = field(default_factory=list)
    mapa_js: list = field(default_factory=list)
    gestor: ErrorManager = None

    @property
    def exito(self) -> bool:
        return not self.gestor.hay_errores

    @property
    def errores(self):
        return self.gestor.errores

    @property
    def advertencias(self):
        return self.gestor.advertencias


def compilar(codigo: str) -> ResultadoCompilacion:
    gestor = ErrorManager()
    fases = {clave: ResultadoFase(clave, titulo) for clave, titulo, _ in FASES}
    res = ResultadoCompilacion(fases=list(fases.values()), gestor=gestor)

    def cerrar(clave, nombre_fase, resumen):
        f = fases[clave]
        f.errores = gestor.errores_de(nombre_fase)
        f.advertencias = gestor.advertencias_de(nombre_fase)
        f.estado = "error" if f.errores else "ok"
        f.resumen = resumen
        return f.estado == "ok"

    # 1. Léxico
    res.tokens = lexer.tokenizar(codigo, gestor)
    cerrar("lexico", LEXICO, f"{len(res.tokens) - 1} tokens reconocidos")

    # 2. Sintáctico
    res.ast = parser.analizar(res.tokens, gestor)
    if cerrar("sintactico", SINTACTICO, f"{len(res.ast.instrucciones)} instrucciones de primer nivel"):
        res.arbol = ast_nodes.arbol_texto(res.ast)

    # 3. Semántico (si hubo errores sintácticos, sobre el árbol parcial)
    res.tabla = semantic.analizar(res.ast, gestor)
    cerrar("semantico", SEMANTICO, f"{len(res.tabla)} símbolos en la tabla")

    # 4. Síntesis
    f = fases["sintesis"]
    if gestor.hay_errores:
        f.estado = "omitida"
        return res
    res.python, res.mapa_py = codegen.generar_python(res.ast, res.tabla)
    res.javascript, res.mapa_js = codegen.generar_js(res.ast, res.tabla)
    f.estado = "ok"
    f.resumen = (
        f"Python: {res.python.count(chr(10))} líneas · "
        f"JavaScript: {res.javascript.count(chr(10))} líneas"
    )
    return res


def _plural(n, palabra):
    return f"{n} {palabra}{'' if n == 1 else ('es' if palabra.endswith('r') else 's')}"


def reporte_errores(res: ResultadoCompilacion, archivo: str = "") -> str:
    """Reporte de texto con el resultado, el resumen por fase y el detalle."""
    exito = res.exito
    lineas = [
        "REPORTE DE COMPILACIÓN - PseudoCompilador 95",
        f"Archivo: {archivo or '(sin nombre)'}",
        f"Fecha:   {datetime.now():%Y-%m-%d %H:%M}",
        "",
        f"RESULTADO: {'COMPILACIÓN EXITOSA' if exito else 'COMPILACIÓN FALLIDA'}",
        f"Total: {_plural(len(res.errores), 'error')}, {_plural(len(res.advertencias), 'advertencia')}",
        "",
        f"{'Fase':<24}{'Errores':>9}{'Advertencias':>14}   Estado",
    ]
    for f in res.fases:
        if f.clave == "sintesis":
            estado = "Código generado (Python y JavaScript)" if f.estado == "ok" else "No se generó: hay errores"
            lineas.append(f"{f.titulo.capitalize():<24}{'-':>9}{'-':>14}   {estado}")
        else:
            estado = "Correcto" if f.estado == "ok" else "Con errores"
            lineas.append(f"{f.titulo.capitalize():<24}{len(f.errores):>9}{len(f.advertencias):>14}   {estado}")

    for titulo, lista in (("ERRORES", res.errores), ("ADVERTENCIAS", res.advertencias)):
        lineas += ["", titulo]
        if not lista:
            lineas.append("  (ninguno)" if titulo == "ERRORES" else "  (ninguna)")
        orden = sorted(lista, key=lambda e: (e.linea, e.columna))
        lineas += [f"  {i}. {e}" for i, e in enumerate(orden, 1)]
    return "\n".join(lineas) + "\n"


def escribir_salidas(res: ResultadoCompilacion, carpeta: Path, nombre: str, archivo: str = "") -> list[Path]:
    """Escribe `<nombre>_errores.txt` y, si no hubo errores, el código traducido
    en `<nombre>_python.txt` y `<nombre>_javascript.txt`. Devuelve las rutas escritas."""
    carpeta.mkdir(parents=True, exist_ok=True)
    errores = carpeta / f"{nombre}_errores.txt"
    python = carpeta / f"{nombre}_python.txt"
    javascript = carpeta / f"{nombre}_javascript.txt"
    errores.write_text(reporte_errores(res, archivo), encoding="utf-8")
    if not res.exito:
        # No se conserva código traducido de una compilación anterior
        python.unlink(missing_ok=True)
        javascript.unlink(missing_ok=True)
        return [errores]
    python.write_text(res.python, encoding="utf-8")
    javascript.write_text(res.javascript, encoding="utf-8")
    return [errores, python, javascript]
