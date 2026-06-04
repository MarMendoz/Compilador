"""
=====================================================================
MÓDULO: tokens.py
=====================================================================
Definición formal de los tokens del lenguaje de entrada.

Un TOKEN es un par <categoría, atributo>.
Un LEXEMA es la secuencia concreta de caracteres leída en la entrada.
Un PATRÓN es la regla (expresión regular / AFD) que describe los
lexemas que pueden asociarse a un token.

Este módulo sólo declara las CATEGORÍAS de tokens. Los patrones y
la construcción de AFDs se encuentran en lexer.py y en la
documentación técnica (definiciones regulares).
=====================================================================
"""

from dataclasses import dataclass
from enum import Enum, auto
from typing import Any, Optional


# ---------------------------------------------------------------------
# 1. Categorías (tipos) de tokens
# ---------------------------------------------------------------------
class TipoToken(Enum):
    # Palabras reservadas / verbos de acción
    VERBO_TRANSFERIR = auto()   # transferir, enviar, mandar, pasar, girar
    CONECTOR_Y       = auto()   # "y"  (une transferencias o destinatarios)
    PREPOSICION_A    = auto()   # "a", "al", "para" → introduce destinatario
    PREPOSICION_MOD  = auto()   # "de", "desde", "con" → modificador intermedio

    # Marcadores de prioridad / urgencia
    URGENTE          = auto()   # urgente, urgentemente, urge, inmediato, ya

    # Datos
    NUMERO           = auto()   # 150000, 100.000, 100  (acotado a 1.000.000)
    MULTIPLICADOR    = auto()   # mil, millon, millones
    MONEDA           = auto()   # gs, guaranies, pyg, usd, dolares
    FECHA            = auto()   # hoy, mañana, ayer
    IDENTIFICADOR    = auto()   # nombre del destinatario (juan, maria, ...)

    # Otras intenciones lingüísticas (opcional, se ignoran/absorben)
    MODAL            = auto()   # "quiero", "quisiera", "podrias", "necesito"

    # Control
    EOF              = auto()   # fin de la entrada
    ERROR            = auto()   # token inválido no recuperable


# ---------------------------------------------------------------------
# 2. Representación de un token concreto
# ---------------------------------------------------------------------
@dataclass
class Token:
    """
    Un token lleva:
      - tipo    : categoría léxica (TipoToken)
      - lexema  : texto original leído (ej. 'enivar')
      - valor   : atributo semántico o lexema normalizado (ej. 'enviar', 150000)
      - pos     : posición (índice de palabra) en la entrada original
      - corregido: True si fue corregido por distancia de edición
      - original: lexema antes de la corrección (sólo si corregido)
    """
    tipo: TipoToken
    lexema: str
    valor: Any = None
    pos: int = 0
    corregido: bool = False
    original: Optional[str] = None

    def __repr__(self) -> str:
        marca = " *" if self.corregido else ""
        return f"<{self.tipo.name}, '{self.lexema}'={self.valor}{marca}>"


# ---------------------------------------------------------------------
# 3. Diccionario léxico (lexemas canónicos y sinónimos)
# ---------------------------------------------------------------------
# Cada entrada: lexema_canónico -> (TipoToken, valor_semántico)
# El valor_semántico es lo que almacenará el token si se reconoce
# exactamente este lexema.
#
# El analizador léxico comparará el lexema de entrada contra estas
# claves; si no coincide exactamente, aplicará distancia de edición
# (Levenshtein) para buscar la mejor corrección.
# ---------------------------------------------------------------------

DICCIONARIO_LEXICO: dict[str, tuple[TipoToken, Any]] = {
    # --- Verbos (todos se normalizan semánticamente al acto TRANSFER) ---
    "transferir": (TipoToken.VERBO_TRANSFERIR, "TRANSFER"),
    "transferi":  (TipoToken.VERBO_TRANSFERIR, "TRANSFER"),
    "transfiere": (TipoToken.VERBO_TRANSFERIR, "TRANSFER"),
    "enviar":     (TipoToken.VERBO_TRANSFERIR, "TRANSFER"),
    "envia":      (TipoToken.VERBO_TRANSFERIR, "TRANSFER"),
    "envio":      (TipoToken.VERBO_TRANSFERIR, "TRANSFER"),
    "mandar":     (TipoToken.VERBO_TRANSFERIR, "TRANSFER"),
    "manda":      (TipoToken.VERBO_TRANSFERIR, "TRANSFER"),
    "mandale":    (TipoToken.VERBO_TRANSFERIR, "TRANSFER"),
    "mandarle":   (TipoToken.VERBO_TRANSFERIR, "TRANSFER"),
    "pasar":      (TipoToken.VERBO_TRANSFERIR, "TRANSFER"),
    "pasale":     (TipoToken.VERBO_TRANSFERIR, "TRANSFER"),
    "girar":      (TipoToken.VERBO_TRANSFERIR, "TRANSFER"),
    "gira":       (TipoToken.VERBO_TRANSFERIR, "TRANSFER"),

    # --- Marcador de urgencia (extensión: prioridad de la transferencia) ---
    "urgente":       (TipoToken.URGENTE, True),
    "urgentemente":  (TipoToken.URGENTE, True),
    "urge":          (TipoToken.URGENTE, True),
    "inmediato":     (TipoToken.URGENTE, True),
    "inmediatamente":(TipoToken.URGENTE, True),
    "ya":            (TipoToken.URGENTE, True),
    "rapido":        (TipoToken.URGENTE, True),
    "rapida":        (TipoToken.URGENTE, True),
    "prioritario":   (TipoToken.URGENTE, True),
    "prioritaria":   (TipoToken.URGENTE, True),

    # --- Modales (expresan intención; no son obligatorios) ---
    "quiero":     (TipoToken.MODAL, None),
    "quisiera":   (TipoToken.MODAL, None),
    "necesito":   (TipoToken.MODAL, None),
    "podrias":    (TipoToken.MODAL, None),
    "puedes":     (TipoToken.MODAL, None),
    "por":        (TipoToken.MODAL, None),
    "favor":      (TipoToken.MODAL, None),
    "porfa":      (TipoToken.MODAL, None),
    "porfavor":   (TipoToken.MODAL, None),

    # --- Conectores y preposiciones ---
    "y":          (TipoToken.CONECTOR_Y, "Y"),
    "a":          (TipoToken.PREPOSICION_A, "A"),
    "al":         (TipoToken.PREPOSICION_A, "A"),
    "para":       (TipoToken.PREPOSICION_A, "A"),
    # Preposiciones modificadoras — no introducen destinatarios, se ignoran
    "de":         (TipoToken.PREPOSICION_MOD, None),
    "desde":      (TipoToken.PREPOSICION_MOD, None),
    "con":        (TipoToken.PREPOSICION_MOD, None),

    # Preposiciones ignorables (se descartan como modales)
    # "de inmediato", "de manera urgente", "en seguida"...
    "de":         (TipoToken.MODAL, None),
    "en":         (TipoToken.MODAL, None),
    "manera":     (TipoToken.MODAL, None),
    "seguida":    (TipoToken.URGENTE, True),   # "en seguida" → urgente
    "enseguida":  (TipoToken.URGENTE, True),

    # --- Multiplicadores numéricos ---
    "mil":        (TipoToken.MULTIPLICADOR, 1_000),
    "miles":      (TipoToken.MULTIPLICADOR, 1_000),
    "millon":     (TipoToken.MULTIPLICADOR, 1_000_000),
    "millones":   (TipoToken.MULTIPLICADOR, 1_000_000),
    "m":          (TipoToken.MULTIPLICADOR, 1_000_000),  # "10 M" = 10 millones
    "k":          (TipoToken.MULTIPLICADOR, 1_000),      # "10 k"  = 10 mil

    # --- Monedas (normalización a código ISO-4217) ---
    "gs":          (TipoToken.MONEDA, "PYG"),
    "g":           (TipoToken.MONEDA, "PYG"),
    "guaranies":   (TipoToken.MONEDA, "PYG"),
    "guaranis":    (TipoToken.MONEDA, "PYG"),
    "pyg":         (TipoToken.MONEDA, "PYG"),
    "usd":         (TipoToken.MONEDA, "USD"),
    "dolar":       (TipoToken.MONEDA, "USD"),
    "dolares":     (TipoToken.MONEDA, "USD"),
    "eur":         (TipoToken.MONEDA, "EUR"),
    "euro":        (TipoToken.MONEDA, "EUR"),
    "euros":       (TipoToken.MONEDA, "EUR"),

    # --- Expresiones temporales (se resuelven en análisis semántico) ---
    "hoy":        (TipoToken.FECHA, "HOY"),
    "ahora":      (TipoToken.FECHA, "HOY"),
    "manana":     (TipoToken.FECHA, "MANANA"),   # sin tilde: ya normalizado
    "mañana":     (TipoToken.FECHA, "MANANA"),
    "ayer":       (TipoToken.FECHA, "AYER"),
    "pasado":     (TipoToken.FECHA, "PASADO"),   # "pasado mañana" se maneja aparte
}


# ---------------------------------------------------------------------
# 4. Categorías a las que se aplica corrección por distancia de edición
# ---------------------------------------------------------------------
# Los números y los identificadores NO se corrigen contra el diccionario:
#  - un número se reconoce por su patrón [0-9]+(\.[0-9]{3})* vía AFD
#  - un identificador es cualquier palabra que no sea ni número ni
#    palabra reservada; no tiene sentido "corregirlo" a otra cosa.
TIPOS_CORREGIBLES = {
    TipoToken.VERBO_TRANSFERIR,
    TipoToken.CONECTOR_Y,
    TipoToken.PREPOSICION_A,
    TipoToken.URGENTE,
    TipoToken.MULTIPLICADOR,
    TipoToken.MONEDA,
    TipoToken.FECHA,
    TipoToken.MODAL,
}
