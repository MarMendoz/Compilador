"""
=====================================================================
MÓDULO: lexer.py
=====================================================================
Analizador léxico.

Responsabilidades:
  1. Descomponer la entrada en lexemas (pre-procesamiento).
  2. Clasificar cada lexema como uno de los tokens definidos en
     tokens.py, aplicando:
       (a) patrones regulares simulando un AFD para números
       (b) búsqueda directa en el diccionario léxico
       (c) si no hay coincidencia exacta, CORRECCIÓN por distancia
           de edición de Levenshtein sobre las claves corregibles.
  3. Poblar la tabla de símbolos con las entradas encontradas.
  4. Reportar errores léxicos no recuperables.

--------------------------------------------------------------------
Por qué Levenshtein y no Hamming
--------------------------------------------------------------------
La distancia de HAMMING sólo está definida entre cadenas de la misma
longitud y sólo cuenta SUSTITUCIONES. Los errores reales del usuario
son de tres tipos:
    - sustitución    ("oy"   → "hoy" requiere INSERTAR una 'h')
    - inserción      ("enivar" → "enviar" requiere BORRAR y mover)
    - eliminación    ("maana" → "manana")
Levenshtein contempla los tres, por eso es la elección adecuada.
Hamming se descarta porque fallaría en cuanto los lexemas difieran
en longitud (el caso más frecuente de error de tipeo).
=====================================================================
"""

import re
import unicodedata
from typing import Optional

from tokens import (
    Token, TipoToken,
    DICCIONARIO_LEXICO,
    TIPOS_CORREGIBLES,
)
from tabla_simbolos import TablaSimbolos
from errores import GestorErrores


# ---------------------------------------------------------------------
# 1. Distancia de Levenshtein (programación dinámica)
# ---------------------------------------------------------------------
def levenshtein(a: str, b: str) -> int:
    """
    Distancia mínima de edición entre las cadenas a y b.
    Complejidad: O(|a|·|b|) tiempo, O(min(|a|,|b|)) memoria.
    """
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a               # aseguramos |a| >= |b|
    if len(b) == 0:
        return len(a)

    fila_previa = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        fila_actual = [i]
        for j, cb in enumerate(b, start=1):
            ins = fila_actual[j - 1] + 1
            bor = fila_previa[j] + 1
            sus = fila_previa[j - 1] + (0 if ca == cb else 1)
            fila_actual.append(min(ins, bor, sus))
        fila_previa = fila_actual
    return fila_previa[-1]


# ---------------------------------------------------------------------
# 2. Patrón numérico: AFD simulado con expresión regular
# ---------------------------------------------------------------------
#   Definición regular:
#       digito    -> [0-9]
#       entero    -> digito+
#       grupo3    -> digito digito digito
#       numero    -> entero ( (. | ,) grupo3 )*
#
#   Autómata finito determinista (estados):
#       q0 -- dígito --> q1 (aceptador)
#       q1 -- dígito --> q1
#       q1 -- '.'|',' --> q2
#       q2 -- dígito --> q3
#       q3 -- dígito --> q4
#       q4 -- dígito --> q1 (aceptador, vuelve)
#
#   Implementado mediante re por brevedad. En la documentación técnica
#   se muestra el AFD dibujado y la tabla de transición.
#
#   COTA SUPERIOR del valor numérico (extensión del TP):
#       Se acepta sólo el rango  1 ≤ N ≤ 1.000.000   (un millón)
#       Esta cota se aplica DESPUÉS de reconocer el lexema, ya que
#       expresarla como expresión regular sobre cifras es engorroso
#       (requeriría una unión de patrones por longitud). Está
#       documentada formalmente en el documento técnico.
# ---------------------------------------------------------------------
RE_NUMERO = re.compile(r"^\d+(?:[.,]\d{3})*$")
RE_NUMERO_SIMPLE = re.compile(r"^\d+$")

MONTO_MAXIMO = 1_000_000   # acotación del TP: hasta 1 millón en cifras
MONTO_MINIMO = 1


def es_numero(lexema: str) -> bool:
    return bool(RE_NUMERO.match(lexema))


def parsear_numero(lexema: str) -> int:
    """
    Convierte el lexema reconocido como NUMERO a un entero.
    Acepta  '150000', '150.000', '150,000' → 150000.
    """
    limpio = lexema.replace(".", "").replace(",", "")
    return int(limpio)


# ---------------------------------------------------------------------
# 3. Normalización de texto (pre-léxico)
# ---------------------------------------------------------------------
def normalizar(texto: str) -> str:
    """
    Pasos:
      - minúsculas
      - eliminar acentos (NFD + remover combining marks)
      - colapsar espacios
    Se conserva 'ñ' porque transmite significado (mañana).
    """
    texto = texto.lower().strip()
    # preservamos ñ temporalmente
    texto = texto.replace("ñ", "__NYE__")
    # eliminamos diacríticos
    texto = unicodedata.normalize("NFD", texto)
    texto = "".join(ch for ch in texto if unicodedata.category(ch) != "Mn")
    texto = texto.replace("__NYE__", "ñ")
    # colapsar espacios y eliminar signos de puntuación no relevantes
    texto = re.sub(r"[¿?¡!;:]", " ", texto)
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto


def tokenizar_en_lexemas(texto: str) -> list[str]:
    """
    Separa la entrada en lexemas candidatos.

    Reglas:
    - Números con separador de miles correcto (grupos de 3):  150.000, 1.000.000
      → se preservan como un solo lexema.
    - Números decimales (punto/coma + 1-2 dígitos): 54.5, 15,0
      → se marcan con el prefijo '__DEC__' para que el lexer los reporte
      como error claro en lugar de partirlos en dos tokens.
    - Números simples: 300, 50000 → se preservan.
    - Palabras: secuencias de letras.
    """
    # primero capturar decimales antes que el patrón de miles los confunda
    patron = re.compile(
        r"\d+[.,]\d{3}(?:[.,]\d{3})*"   # miles bien formados
        r"|\d+[.,]\d{1,2}(?!\d)"         # decimal (1 o 2 cifras tras punto/coma)
        r"|\d+"                           # entero simple
        r"|[a-zñ]+"                       # palabra
    )
    resultado = []
    for m in patron.finditer(texto):
        tok = m.group()
        # detectar si es un número con decimal no válido como separador de miles
        if re.match(r"^\d+[.,]\d{1,2}$", tok):
            resultado.append("__DEC__" + tok)
        else:
            resultado.append(tok)
    return resultado


# ---------------------------------------------------------------------
# 4. Analizador léxico
# ---------------------------------------------------------------------
class AnalizadorLexico:
    """
    Convierte un string de entrada en una lista de Tokens.

    Parámetros:
        umbral_correccion : distancia máxima aceptable para corregir
                            un lexema desconocido (por defecto 2).
    """

    def __init__(self, tabla: TablaSimbolos,
                 errores: GestorErrores,
                 umbral_correccion: int = 2) -> None:
        self.tabla = tabla
        self.errores = errores
        self.umbral = umbral_correccion

        # Índice por tipo: {TipoToken: [lexemas_canónicos...]}
        self._indice: dict[TipoToken, list[str]] = {}
        for lex, (tipo, _) in DICCIONARIO_LEXICO.items():
            self._indice.setdefault(tipo, []).append(lex)

        # Todos los lexemas corregibles en una lista plana
        self._corregibles: list[str] = [
            lex for lex, (t, _) in DICCIONARIO_LEXICO.items()
            if t in TIPOS_CORREGIBLES
        ]

    # -----------------------------------------------------------------
    def analizar(self, texto: str) -> list[Token]:
        texto_norm = normalizar(texto)
        lexemas = tokenizar_en_lexemas(texto_norm)
        tokens: list[Token] = []

        for i, lex in enumerate(lexemas):
            tok = self._clasificar(lex, i)
            if tok is not None:
                tokens.append(tok)
                self._registrar_en_tabla(tok)

        tokens.append(Token(TipoToken.EOF, "$", None, len(lexemas)))
        return tokens

    # -----------------------------------------------------------------
    def _clasificar(self, lex: str, pos: int) -> Optional[Token]:
        # (a.0) número decimal — no soportado, se reporta y se toma la parte entera
        if lex.startswith("__DEC__"):
            original = lex[7:]   # quitar el prefijo
            parte_entera = int(re.split(r"[.,]", original)[0])
            self.errores.advertencia(
                f"monto decimal '{original}' no soportado "
                f"(el sistema sólo acepta enteros); "
                f"se toma la parte entera: {parte_entera}",
                pos=pos,
                sug="use un monto entero, ej: 54 en lugar de 54.5",
            )
            return Token(TipoToken.NUMERO, original, parte_entera, pos,
                         corregido=True, original=original)

        # (a) número entero (con o sin separador de miles correcto)
        if es_numero(lex):
            valor = parsear_numero(lex)
            # Validación de la cota: 1 ≤ N ≤ 1.000.000.
            # El número se admite (no se descarta) pero se reporta como
            # error semántico para que el flujo continúe; así seguimos
            # detectando otros problemas en la misma frase.
            if valor < MONTO_MINIMO or valor > MONTO_MAXIMO:
                self.errores.semantico(
                    f"monto {valor} fuera del rango permitido "
                    f"[{MONTO_MINIMO}, {MONTO_MAXIMO}]",
                    pos=pos,
                    sug=f"el TP acota los montos en cifras a {MONTO_MAXIMO:,}",
                )
            return Token(TipoToken.NUMERO, lex, valor, pos)

        # (b) búsqueda exacta en el diccionario
        if lex in DICCIONARIO_LEXICO:
            tipo, valor = DICCIONARIO_LEXICO[lex]
            return Token(tipo, lex, valor, pos)

        # (c) intento de corrección por Levenshtein
        # ------------------------------------------------------------
        # Estrategia de corrección (conservadora, con salvaguardas):
        #
        # 1. Umbral adaptativo por longitud del lexema.
        #
        # 2. Primer carácter debe coincidir
        #    Justificación: los typos reales casi siempre preservan
        #    el inicio de la palabra ('enivar→enviar', 'oy→hoy').
        #
        # 3. El candidato no debe ser subcadena contigua del lexema
        #    (ni viceversa). Evita 'envios'→'envio', etc.
        #
        # 4. Si el candidato es MÁS CORTO que el lexema, se exige
        #    distancia ≤ 1. Motivación: transformar 'mariana' (7)
        #    en 'manana' (6) cuesta distancia 2 y produce un cambio
        #    semántico drástico (nombre propio → fecha). El usuario
        #    agregando letras de más es raro; lo común es el typo
        #    con distancia 1 (ej. 'manaana'→'manana').
        #
        # IMPORTANTE: las salvaguardas se aplican como FILTRO; si el
        # mejor candidato no pasa, probamos el siguiente mejor, y así
        # sucesivamente. Esto permite p.ej. que 'envair' se corrija a
        # 'enviar' (dist 2, mismas longitudes → OK) en lugar de a
        # 'envia' (dist 2 también, pero más corto → falla salvaguarda 4).
        # ------------------------------------------------------------
        umbral_efectivo = self._umbral_adaptativo(len(lex))
        if umbral_efectivo > 0:
            for candidato, dist in self._candidatos_ordenados(lex, umbral_efectivo):
                # salvaguarda 2: mismo inicio
                # excepción: si el candidato es MÁS LARGO que el lexema,
                # el typo puede ser una omisión al inicio ('oy'→'hoy'),
                # por lo que toleramos la diferencia en el primer carácter.
                if (len(candidato) <= len(lex)
                        and candidato[0] != lex[0]):
                    continue
                # salvaguarda 3: el candidato no debe ser subcadena del
                # lexema (evita 'envios' → 'envio'). Nótese que la
                # implicación inversa (lex ⊂ candidato) es justamente
                # el caso típico de typo por omisión ('oy' ⊂ 'hoy'),
                # que SÍ queremos corregir.
                if candidato in lex:
                    continue
                # salvaguarda 4: si el candidato es más corto, dist ≤ 1
                if len(candidato) < len(lex) and dist > 1:
                    continue
                # candidato aceptado
                tipo, valor = DICCIONARIO_LEXICO[candidato]
                self.errores.advertencia(
                    f"lexema '{lex}' no reconocido; "
                    f"corregido a '{candidato}' "
                    f"(distancia Levenshtein = {dist})",
                    pos=pos,
                    sug=f"¿quiso decir '{candidato}'?",
                )
                return Token(tipo, candidato, valor, pos,
                             corregido=True, original=lex)

        # (d) si no es corregible, lo tratamos como IDENTIFICADOR
        #     (nombre propio del destinatario). Condiciones:
        #       - longitud razonable
        #       - sólo letras
        if lex.isalpha() and 2 <= len(lex) <= 30:
            return Token(TipoToken.IDENTIFICADOR, lex, lex, pos)

        # (e) irrecuperable
        self.errores.lexico(
            f"lexema no reconocido: '{lex}'", pos=pos,
            sug="se ignorará este token",
        )
        return None

    # -----------------------------------------------------------------
    def _umbral_adaptativo(self, n: int) -> int:
        """
        Ajusta el umbral de corrección a la longitud del lexema.

        Objetivo: capturar los errores de tipeo típicos sin provocar
        falsos positivos con nombres propios.

        Tabla elegida (calibrada empíricamente sobre el diccionario):
            longitud 1        → 0   (no corregir, siempre ambiguo)
            longitud 2 – 3    → 1   (p.ej. 'oy'→'hoy')
            longitud 4 – 5    → 1   (p.ej. 'manan'→'manana')
            longitud 6 – 7    → 2   (p.ej. 'envair'→'enviar', swap a-i)
            longitud ≥ 8      → 2   (tope: más margen causa confusión
                                      con nombres propios largos)
        Los falsos positivos residuales (p.ej. 'maria'→'para') son
        neutralizados por las salvaguardas adicionales aplicadas
        en _clasificar (mismo inicio, no subcadena).
        """
        if n <= 1:
            return 0
        if n <= 5:
            return 1
        return min(2, self.umbral)

    # -----------------------------------------------------------------
    def _candidatos_ordenados(self, lex: str,
                              umbral: int) -> list[tuple[str, int]]:
        """
        Devuelve TODOS los candidatos del diccionario cuya distancia
        Levenshtein al lexema es ≤ umbral, ordenados por:
          (1) menor distancia primero,
          (2) entre empates, candidato más LARGO primero (preferimos
              completar el lexema con letras adicionales antes que
              recortarlo, ya que recortar suele ser un cambio
              semántico más drástico).
        Esta ordenación combinada con las salvaguardas en _clasificar
        permite que, si el primer candidato falla por las salvaguardas,
        se considere automáticamente el siguiente.
        """
        candidatos: list[tuple[str, int]] = []
        for cand in self._corregibles:
            if abs(len(cand) - len(lex)) > umbral:
                continue
            d = levenshtein(lex, cand)
            if d <= umbral:
                candidatos.append((cand, d))
        # ordenar: distancia ascendente, luego longitud descendente
        candidatos.sort(key=lambda x: (x[1], -len(x[0])))
        return candidatos

    # -----------------------------------------------------------------
    def _registrar_en_tabla(self, tok: Token) -> None:
        if tok.tipo == TipoToken.IDENTIFICADOR:
            self.tabla.insertar(tok.valor, "DESTINATARIO")
        elif tok.tipo == TipoToken.NUMERO:
            self.tabla.insertar(str(tok.valor), "MONTO", valor=tok.valor)
        elif tok.tipo == TipoToken.MONEDA:
            self.tabla.insertar(tok.lexema, "MONEDA", valor=tok.valor)
        elif tok.tipo == TipoToken.FECHA:
            self.tabla.insertar(tok.lexema, "FECHA", valor=tok.valor)
        elif tok.tipo == TipoToken.VERBO_TRANSFERIR:
            self.tabla.insertar(tok.lexema, "VERBO", valor=tok.valor)
