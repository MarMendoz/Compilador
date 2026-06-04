"""
=====================================================================
MÓDULO: compilador.py
=====================================================================
Punto de entrada e integración de las fases del compilador.

Flujo:
   entrada (str)
       │
       ▼
   [Analizador Léxico] ──► tokens[]  + tabla de símbolos (primitivos)
       │
       ▼
   [Analizador Sintáctico] ──► lista de TransferenciaAST
       │           (incluye atributos heredados/sintetizados)
       ▼
   [Analizador Semántico] ──► lista de Transfer (normalizadas)
       │
       ▼
   [Generador de salida] ──► TRANSFER {...}  o  TRANSFER_LIST [...]
=====================================================================
"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from tokens import Token
from tabla_simbolos import TablaSimbolos
from errores import GestorErrores
from lexer import AnalizadorLexico
from parser import AnalizadorSintactico, TransferenciaAST
from semantico import AnalizadorSemantico, Transfer, generar_salida


@dataclass
class ResultadoCompilacion:
    entrada:         str
    tokens:          list[Token]           = field(default_factory=list)
    asts:            list[TransferenciaAST] = field(default_factory=list)
    transfers:       list[Transfer]         = field(default_factory=list)
    salida:          str                    = ""
    tabla:           Optional[TablaSimbolos] = None
    errores:         Optional[GestorErrores] = None

    @property
    def ok(self) -> bool:
        return self.errores is not None and not self.errores.hay_errores()


class Compilador:
    """Compilador completo. Es stateless respecto a cada compilación."""

    def __init__(self,
                 umbral_correccion: int = 2,
                 fecha_referencia: Optional[date] = None) -> None:
        self.umbral = umbral_correccion
        self.fecha_ref = fecha_referencia

    def compilar(self, entrada: str) -> ResultadoCompilacion:
        tabla   = TablaSimbolos()
        errores = GestorErrores()
        res = ResultadoCompilacion(entrada=entrada,
                                   tabla=tabla, errores=errores)

        # --- fase 1: léxico ---------------------------------------
        lex = AnalizadorLexico(tabla, errores, self.umbral)
        res.tokens = lex.analizar(entrada)

        if errores.hay_errores():
            # seguimos intentando el parser si sólo hay advertencias
            pass

        # --- fase 2: sintáctico -----------------------------------
        par = AnalizadorSintactico(res.tokens, errores)
        res.asts = par.analizar_con_duplicados()

        # --- fase 3: semántico ------------------------------------
        sem = AnalizadorSemantico(tabla, errores, self.fecha_ref)
        res.transfers = sem.analizar(res.asts)

        # --- fase 4: generación de salida -------------------------
        res.salida = generar_salida(res.transfers)
        return res


# ---------------------------------------------------------------------
# Traza bonita de la compilación (para debugging y defensa oral)
# ---------------------------------------------------------------------
def imprimir_traza(res: ResultadoCompilacion) -> None:
    ancho = 72
    sep = "═" * ancho
    print(sep)
    print(f"ENTRADA: {res.entrada!r}")
    print(sep)

    print("\n── FASE 1: ANÁLISIS LÉXICO ─────────────────────────────")
    for t in res.tokens:
        if t.tipo.name == "EOF":
            print(f"  {t}")
        else:
            print(f"  {t}")

    print("\n── TABLA DE SÍMBOLOS ───────────────────────────────────")
    print(res.tabla.imprimir())

    print("\n── FASE 2: ANÁLISIS SINTÁCTICO (AST) ───────────────────")
    for i, ast in enumerate(res.asts, start=1):
        print(f"  Transferencia #{i}:")
        print(f"    monto       (s) = {ast.monto}")
        print(f"    multiplic.  (s) = {ast.multiplicador}")
        print(f"    moneda      (s) = {ast.moneda}")
        print(f"    destinatario(s) = {ast.destinatario}")
        print(f"    fecha       (s) = {ast.fecha}")
        print(f"    heredados   (h) : "
              f"monto={ast.heredado_monto}, mult={ast.heredado_mult}, "
              f"moneda={ast.heredado_moneda}, fecha={ast.heredado_fecha}")
        print(f"    monto final (s) = {ast.monto_final()}")

    print("\n── FASE 3: ANÁLISIS SEMÁNTICO (Transfers) ─────────────")
    for i, t in enumerate(res.transfers, start=1):
        print(f"  [{i}] {t.to_dict()}")

    print("\n── FASE 4: LENGUAJE DESTINO ───────────────────────────")
    print(res.salida)

    if res.errores.errores:
        print("\n── ERRORES / ADVERTENCIAS ──────────────────────────────")
        print(res.errores.reporte())
    print(sep)
