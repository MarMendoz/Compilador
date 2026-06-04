"""
=====================================================================
MÓDULO: semantico.py
=====================================================================
Analizador semántico.

Fases:
  1. Completar atributos faltantes mediante los HEREDADOS
     propagados desde el parser (monto, moneda, fecha).
  2. NORMALIZAR:
        - monedas  → código ISO (PYG, USD, EUR)
        - fechas   → AAAA-MM-DD
        - nombres  → capitalización consistente
        - montos   → enteros con multiplicadores ya aplicados
  3. VALIDAR consistencia semántica:
        - toda transferencia debe tener monto y destinatario
        - monedas válidas
        - fecha por defecto = hoy (con advertencia)
  4. GENERAR la estructura de salida (TRANSFER o TRANSFER_LIST).
=====================================================================
"""

from __future__ import annotations
from dataclasses import dataclass, field, asdict
from datetime import date, timedelta
from typing import Any, Optional

from parser import TransferenciaAST
from tabla_simbolos import TablaSimbolos
from errores import GestorErrores


# ---------------------------------------------------------------------
# Estructura de salida (lenguaje destino)
# ---------------------------------------------------------------------
@dataclass
class Transfer:
    amount:    int
    currency:  str
    recipient: str
    date:      str            # ISO 8601: AAAA-MM-DD
    priority:  str = "NORMAL" # NORMAL | URGENT

    def to_dict(self) -> dict:
        return {
            "amount":    self.amount,
            "currency":  self.currency,
            "recipient": self.recipient,
            "date":      self.date,
            "priority":  self.priority,
        }


# ---------------------------------------------------------------------
# Analizador semántico
# ---------------------------------------------------------------------
class AnalizadorSemantico:

    MONEDA_POR_DEFECTO = "PYG"     # Paraguay

    def __init__(self, tabla: TablaSimbolos,
                 errores: GestorErrores,
                 fecha_referencia: Optional[date] = None) -> None:
        self.tabla = tabla
        self.errores = errores
        self.hoy = fecha_referencia or date.today()

    # -----------------------------------------------------------------
    def analizar(self, asts: list[TransferenciaAST]) -> list[Transfer]:
        resultado: list[Transfer] = []

        for idx, ast in enumerate(asts):
            # 1. resolver atributos con herencia
            monto  = ast.monto_final()
            moneda = ast.moneda_final()
            fecha_sem = ast.fecha_final()
            destinatario = ast.destinatario

            # 2. validaciones
            if destinatario is None:
                self.errores.semantico(
                    f"transferencia #{idx+1}: falta destinatario",
                )
                continue
            if monto is None:
                self.errores.semantico(
                    f"transferencia a '{destinatario}': falta el monto",
                )
                continue
            if monto <= 0:
                self.errores.semantico(
                    f"transferencia a '{destinatario}': "
                    f"monto inválido ({monto})",
                )
                continue

            # 3. normalizaciones
            fecha_iso = self._resolver_fecha(fecha_sem)
            if fecha_sem is None:
                self.errores.advertencia(
                    f"transferencia a '{destinatario}': "
                    f"no se especificó fecha, se asume hoy ({fecha_iso})",
                )

            if moneda is None or moneda == "":
                moneda = self.MONEDA_POR_DEFECTO
                self.errores.advertencia(
                    f"transferencia a '{destinatario}': "
                    f"no se especificó moneda, se asume {moneda}",
                )

            nombre = self._normalizar_nombre(destinatario)

            tr = Transfer(
                amount=monto,
                currency=moneda,
                recipient=nombre,
                date=fecha_iso,
                priority="URGENT" if ast.urgente else "NORMAL",
            )
            resultado.append(tr)

            # Enriquecer tabla de símbolos con valor resuelto
            etiqueta_urg = " [URG]" if ast.urgente else ""
            self.tabla.insertar(nombre, "DESTINATARIO",
                                valor=f"{moneda} {monto} @ {fecha_iso}{etiqueta_urg}")

        return resultado

    # -----------------------------------------------------------------
    def _resolver_fecha(self, expr: Optional[str]) -> str:
        """
        Convierte expresiones simbólicas a fechas ISO.
        """
        if expr is None:
            return self.hoy.isoformat()
        mapeo = {
            "HOY":     self.hoy,
            "MANANA":  self.hoy + timedelta(days=1),
            "AYER":    self.hoy - timedelta(days=1),
            "PASADO":  self.hoy + timedelta(days=2),
        }
        d = mapeo.get(expr)
        if d is None:
            self.errores.semantico(
                f"expresión temporal desconocida: '{expr}'",
            )
            return self.hoy.isoformat()
        return d.isoformat()

    # -----------------------------------------------------------------
    def _normalizar_nombre(self, nombre: str) -> str:
        """Capitaliza el nombre (juan → Juan, maria → Maria)."""
        return nombre.strip().capitalize()


# ---------------------------------------------------------------------
# Generación de salida (lenguaje destino)
# ---------------------------------------------------------------------
def generar_salida(transfers: list[Transfer], bonito: bool = True) -> str:
    """
    Genera la representación textual de la salida.
    Si hay una sola transferencia  -> TRANSFER { ... }
    Si hay múltiples               -> TRANSFER_LIST [ TRANSFER{...}, ... ]
    """
    if not transfers:
        return "(sin transferencias válidas)"

    if len(transfers) == 1:
        return _formatear_transfer(transfers[0], bonito)

    cuerpos = [_formatear_transfer(t, bonito, sangria=1) for t in transfers]
    unidos = ",\n".join(cuerpos)
    return f"TRANSFER_LIST [\n{unidos}\n]"


def _formatear_transfer(t: Transfer, bonito: bool,
                        sangria: int = 0) -> str:
    pad = "  " * sangria
    pad_in = "  " * (sangria + 1)
    return (
        f"{pad}TRANSFER {{\n"
        f"{pad_in}amount:    {t.amount}\n"
        f"{pad_in}currency:  \"{t.currency}\"\n"
        f"{pad_in}recipient: \"{t.recipient}\"\n"
        f"{pad_in}date:      \"{t.date}\"\n"
        f"{pad_in}priority:  \"{t.priority}\"\n"
        f"{pad}}}"
    )
