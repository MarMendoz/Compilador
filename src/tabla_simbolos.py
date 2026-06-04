"""
=====================================================================
MÓDULO: tabla_simbolos.py
=====================================================================
Tabla de símbolos del compilador.

En un compilador tradicional, la tabla de símbolos almacena información
sobre identificadores (variables, funciones, tipos). En este
procesador de lenguaje natural, la tabla guarda:

  - los destinatarios mencionados en la entrada (identificadores)
  - los montos reconocidos
  - las monedas
  - las fechas (con su fecha absoluta resuelta)

La tabla se construye durante el análisis léxico (entradas de símbolos
primitivos) y se enriquece durante el análisis semántico.
=====================================================================
"""

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class EntradaSimbolo:
    """Una fila de la tabla de símbolos."""
    nombre: str                  # clave (lexema normalizado)
    categoria: str               # DESTINATARIO | MONTO | MONEDA | FECHA | VERBO
    valor: Any = None            # atributo semántico (valor resuelto)
    apariciones: int = 1         # cuántas veces apareció en la entrada
    extra: dict = field(default_factory=dict)  # metadata adicional


class TablaSimbolos:
    """Tabla de símbolos simple, basada en diccionario."""

    def __init__(self) -> None:
        self._tabla: dict[tuple[str, str], EntradaSimbolo] = {}

    # ---- operaciones básicas ------------------------------------------
    def insertar(self, nombre: str, categoria: str,
                 valor: Any = None, **extra) -> EntradaSimbolo:
        """Inserta o actualiza un símbolo."""
        clave = (categoria, nombre)
        if clave in self._tabla:
            self._tabla[clave].apariciones += 1
            # si se pasa un valor nuevo, lo preservamos
            if valor is not None and self._tabla[clave].valor is None:
                self._tabla[clave].valor = valor
            if extra:
                self._tabla[clave].extra.update(extra)
        else:
            self._tabla[clave] = EntradaSimbolo(
                nombre=nombre, categoria=categoria,
                valor=valor, extra=dict(extra)
            )
        return self._tabla[clave]

    def buscar(self, nombre: str, categoria: str) -> Optional[EntradaSimbolo]:
        return self._tabla.get((categoria, nombre))

    def todos(self) -> list[EntradaSimbolo]:
        return list(self._tabla.values())

    def por_categoria(self, categoria: str) -> list[EntradaSimbolo]:
        return [e for e in self._tabla.values() if e.categoria == categoria]

    # ---- visualización -------------------------------------------------
    def imprimir(self) -> str:
        if not self._tabla:
            return "(tabla de símbolos vacía)"
        líneas = [
            "┌─────────────────┬──────────────┬──────────────────────┬───────┐",
            "│ CATEGORÍA       │ NOMBRE       │ VALOR                │ #APAR │",
            "├─────────────────┼──────────────┼──────────────────────┼───────┤",
        ]
        for e in sorted(self._tabla.values(),
                        key=lambda x: (x.categoria, x.nombre)):
            valor = "" if e.valor is None else str(e.valor)
            líneas.append(
                f"│ {e.categoria:<15} │ {e.nombre:<12} │ {valor:<20} │ {e.apariciones:<5} │"
            )
        líneas.append(
            "└─────────────────┴──────────────┴──────────────────────┴───────┘"
        )
        return "\n".join(líneas)
