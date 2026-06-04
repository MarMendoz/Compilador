"""
=====================================================================
MÓDULO: errores.py
=====================================================================
Sistema centralizado de gestión de errores léxicos, sintácticos y
semánticos. Todos los errores se coleccionan para poder reportarlos
al final en lugar de abortar en la primera falla (recuperación).
=====================================================================
"""

from dataclasses import dataclass
from enum import Enum


class NivelError(Enum):
    LEXICO    = "LEXICO"
    SINTACTICO = "SINTACTICO"
    SEMANTICO  = "SEMANTICO"
    ADVERTENCIA = "ADVERTENCIA"


@dataclass
class Error:
    nivel: NivelError
    mensaje: str
    pos: int = -1          # posición aproximada (índice de palabra)
    sugerencia: str = ""   # texto de apoyo (ej. "¿quiso decir 'enviar'?")

    def __str__(self) -> str:
        base = f"[{self.nivel.value}]"
        if self.pos >= 0:
            base += f" (posición {self.pos})"
        base += f" {self.mensaje}"
        if self.sugerencia:
            base += f"  → {self.sugerencia}"
        return base


class GestorErrores:
    """Acumulador de errores y advertencias del compilador."""

    def __init__(self) -> None:
        self.errores: list[Error] = []

    def agregar(self, nivel: NivelError, mensaje: str,
                pos: int = -1, sugerencia: str = "") -> None:
        self.errores.append(Error(nivel, mensaje, pos, sugerencia))

    # atajos
    def lexico(self, msg: str, pos: int = -1, sug: str = "") -> None:
        self.agregar(NivelError.LEXICO, msg, pos, sug)

    def sintactico(self, msg: str, pos: int = -1, sug: str = "") -> None:
        self.agregar(NivelError.SINTACTICO, msg, pos, sug)

    def semantico(self, msg: str, pos: int = -1, sug: str = "") -> None:
        self.agregar(NivelError.SEMANTICO, msg, pos, sug)

    def advertencia(self, msg: str, pos: int = -1, sug: str = "") -> None:
        self.agregar(NivelError.ADVERTENCIA, msg, pos, sug)

    def hay_errores(self) -> bool:
        """True si hay errores propiamente dichos (no sólo advertencias)."""
        return any(e.nivel != NivelError.ADVERTENCIA for e in self.errores)

    def hay_advertencias(self) -> bool:
        return any(e.nivel == NivelError.ADVERTENCIA for e in self.errores)

    def reporte(self) -> str:
        if not self.errores:
            return "(sin errores ni advertencias)"
        return "\n".join(str(e) for e in self.errores)
