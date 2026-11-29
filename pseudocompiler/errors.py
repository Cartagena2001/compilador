"""Gestor de errores del compilador.

Cada fase (léxica, sintáctica, semántica) registra aquí sus errores y
advertencias, siempre con la línea y columna donde se detectaron.

Todas las fases de análisis se ejecutan aunque una anterior tenga errores, para
reportarlos juntos. Para no mostrar errores en cascada, se descarta un error o
advertencia de una línea que ya tiene un error de una fase anterior: casi
siempre es consecuencia de ese primer error.
"""

from dataclasses import dataclass, field

LEXICO = "LÉXICO"
SINTACTICO = "SINTÁCTICO"
SEMANTICO = "SEMÁNTICO"
ORDEN_FASES = {LEXICO: 0, SINTACTICO: 1, SEMANTICO: 2}


@dataclass
class CompilerError:
    fase: str
    mensaje: str
    linea: int
    columna: int = 0
    es_advertencia: bool = False

    def __str__(self) -> str:
        fase = self.fase.lower()
        tipo = "Error"
        if self.es_advertencia:
            tipo, fase = "Advertencia", fase[:-1] + "a"
        return f"{tipo} {fase} en {self.posicion}: {self.mensaje}"

    @property
    def posicion(self) -> str:
        pos = f"línea {self.linea}"
        if self.columna:
            pos += f", columna {self.columna}"
        return pos


@dataclass
class ErrorManager:
    errores: list = field(default_factory=list)
    advertencias: list = field(default_factory=list)

    def error(self, fase, mensaje, linea, columna=0):
        if not self._en_cascada(fase, linea):
            self.errores.append(CompilerError(fase, mensaje, linea, columna))

    def advertencia(self, fase, mensaje, linea, columna=0):
        if not self._en_cascada(fase, linea):
            self.advertencias.append(CompilerError(fase, mensaje, linea, columna, True))

    def _en_cascada(self, fase, linea) -> bool:
        """La línea ya tiene un error de una fase anterior."""
        orden = ORDEN_FASES[fase]
        return any(e.linea == linea and ORDEN_FASES[e.fase] < orden for e in self.errores)

    def errores_de(self, fase):
        return [e for e in self.errores if e.fase == fase]

    def advertencias_de(self, fase):
        return [e for e in self.advertencias if e.fase == fase]

    @property
    def hay_errores(self) -> bool:
        return bool(self.errores)
