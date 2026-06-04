"""
=====================================================================
MÓDULO: parser.py
=====================================================================
Analizador sintáctico + traductor dirigido por la sintaxis.

-------------------------------------------------------------------
GRAMÁTICA ORIGINAL  (con recursión por la izquierda y ambigüedades)
-------------------------------------------------------------------
    S     -> Modal? Verbo ListaT
    ListaT -> ListaT 'y' Transf  |  Transf
    Transf -> Monto Moneda? ListaDest Fecha?
           |  Monto Moneda? Fecha? ListaDest
    ListaDest -> ListaDest 'y' Dest  |  'a' Ident
    Dest   -> 'a' Ident | Ident
    Monto  -> NUMERO MULTIPLICADOR? | NUMERO
    Fecha  -> FECHA
    Moneda -> MONEDA
    Ident  -> IDENTIFICADOR

Problemas:
  (1) ListaT y ListaDest son recursivas POR LA IZQUIERDA
      → hay que eliminarlas para parser predictivo.
  (2) Transf tiene dos producciones que comienzan por Monto
      (factor común) y además un orden no determinístico de
      Moneda / Fecha / ListaDest.

-------------------------------------------------------------------
GRAMÁTICA TRANSFORMADA (sin recursión izq. + factorizada + LL(1))
-------------------------------------------------------------------
La eliminación de recursión izquierda estándar

        A  -> A α | β
        →
        A  -> β A'
        A' -> α A' | ε

se aplica a ListaT y ListaDest:

    S       -> ModalOpt Verbo ListaT
    ModalOpt -> MODAL | ε

    ListaT  -> Transf ListaT'
    ListaT' -> 'y' Transf ListaT' | ε

    Transf  -> Monto RestoT
    RestoT  -> Moneda ColaT
             | ColaT
    ColaT   -> Fecha ListaDest
             | ListaDest FechaOpt
    FechaOpt-> Fecha | ε

    ListaDest -> 'a' Ident ListaDest'
    ListaDest' -> 'y' DestResto ListaDest' | ε
    DestResto  -> 'a' Ident | Ident      (*)

    Monto   -> NUMERO MultOpt
    MultOpt -> MULTIPLICADOR | ε

    Moneda  -> MONEDA
    Fecha   -> FECHA
    Ident   -> IDENTIFICADOR

 (*) en "a juan y a maria"  aparece 'a'; en "a juan y maria" no.
     DestResto factoriza ambos casos.

-------------------------------------------------------------------
CONJUNTOS PRIMERO (abreviado) — utilizados por el parser LL(1)
-------------------------------------------------------------------
   PRIMERO(S)          = { MODAL, VERBO_TRANSFERIR }
   PRIMERO(ModalOpt)   = { MODAL, ε }
   PRIMERO(ListaT)     = { NUMERO }
   PRIMERO(ListaT')    = { CONECTOR_Y, ε }
   PRIMERO(Transf)     = { NUMERO }
   PRIMERO(RestoT)     = { MONEDA, FECHA, PREPOSICION_A }
   PRIMERO(ColaT)      = { FECHA, PREPOSICION_A }
   PRIMERO(FechaOpt)   = { FECHA, ε }
   PRIMERO(ListaDest)  = { PREPOSICION_A }
   PRIMERO(ListaDest') = { CONECTOR_Y, ε }
   PRIMERO(DestResto)  = { PREPOSICION_A, IDENTIFICADOR }
   PRIMERO(Monto)      = { NUMERO }
   PRIMERO(MultOpt)    = { MULTIPLICADOR, ε }
   PRIMERO(Moneda)     = { MONEDA }
   PRIMERO(Fecha)      = { FECHA }

-------------------------------------------------------------------
CONJUNTOS SIGUIENTE (los críticos para decisiones LL(1))
-------------------------------------------------------------------
   SIGUIENTE(ModalOpt) = PRIMERO(Verbo) = { VERBO_TRANSFERIR }
   SIGUIENTE(ListaT')  = { $ }
   SIGUIENTE(FechaOpt) = PRIMERO(ListaT') ∪ { $ } = { CONECTOR_Y, $ }
   SIGUIENTE(MultOpt)  = { MONEDA, FECHA, PREPOSICION_A,
                           CONECTOR_Y, $ }
   SIGUIENTE(ListaDest')= { FECHA, CONECTOR_Y, $ }

La gramática resultante es LL(1): los conjuntos PRIMERO de producciones
alternativas son disjuntos y ε sólo aparece donde SIGUIENTE no se
solapa con el otro PRIMERO.

-------------------------------------------------------------------
TRADUCCIÓN DIRIGIDA POR LA SINTAXIS
-------------------------------------------------------------------
Los atributos sintetizados y heredados están detallados en el
documento técnico. Aquí los resumimos:

 Atributos sintetizados (.s):
   Monto.monto_s, Moneda.moneda_s, Fecha.fecha_s,
   Transf.trans_s (un diccionario listo),
   ListaT.lista_s  (lista de transferencias).

 Atributos heredados (.h):
   Transf2.monto_h   <- ListaT1.monto_s    (propaga monto)
   Transf2.fecha_h   <- ListaT1.fecha_s    (propaga fecha)
   Transf2.moneda_h  <- ListaT1.moneda_s   (propaga moneda)

 Regla clave (propagación a la derecha del "y"):
   ListaT  ->  Transf   ListaT'
       ListaT'.monto_h  = Transf.monto_s   <-- heredado
       ListaT'.fecha_h  = Transf.fecha_s
       ListaT'.moneda_h = Transf.moneda_s

 Y dentro de una transferencia, si no se especifica cierto campo,
 se completa con el heredado (ejemplo canónico: "a juan y a maria"
 la segunda transferencia hereda monto y fecha de la primera).
=====================================================================
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional

from tokens import Token, TipoToken
from errores import GestorErrores


# ---------------------------------------------------------------------
# Estructuras intermedias producidas por el traductor
# ---------------------------------------------------------------------
@dataclass
class TransferenciaAST:
    """Representación semántica de UNA transferencia, previa a la
    normalización final (que hace el analizador semántico)."""
    monto:        Optional[int]   = None  # atributo sintetizado
    multiplicador: Optional[int]  = None  # si se usó "mil", "millon"
    moneda:       Optional[str]   = None  # PYG, USD, ...
    destinatario: Optional[str]   = None  # nombre
    fecha:        Optional[str]   = None  # HOY, MANANA, ...
    urgente:      bool             = False  # marcador de prioridad (heredado de S)
    # atributos heredados (se completan si faltan)
    heredado_monto:  Optional[int] = None
    heredado_moneda: Optional[str] = None
    heredado_fecha:  Optional[str] = None
    heredado_mult:   Optional[int] = None

    def monto_final(self) -> Optional[int]:
        base = self.monto if self.monto is not None else self.heredado_monto
        mult = (self.multiplicador
                if self.multiplicador is not None
                else self.heredado_mult)
        if base is None:
            return None
        return base * mult if mult else base

    def moneda_final(self) -> str:
        return self.moneda or self.heredado_moneda or "PYG"

    def fecha_final(self) -> Optional[str]:
        return self.fecha or self.heredado_fecha


# ---------------------------------------------------------------------
# Analizador sintáctico
# ---------------------------------------------------------------------
class AnalizadorSintactico:
    """
    Parser predictivo por descenso recursivo.
    Cada método no-terminal consume tokens y devuelve sus
    atributos sintetizados.
    """

    def __init__(self, tokens: list[Token], errores: GestorErrores) -> None:
        self.tokens = tokens
        self.pos = 0
        self.errores = errores
        # filtrar modales aislados: se permite uno solo al principio
        # (lo hace la producción ModalOpt)

    # ---- utilidades --------------------------------------------------
    def _actual(self) -> Token:
        # Protección: nunca leer más allá del EOF (el último token)
        if self.pos >= len(self.tokens):
            return self.tokens[-1]     # siempre es EOF
        return self.tokens[self.pos]

    def _mirar(self, *tipos: TipoToken) -> bool:
        return self._actual().tipo in tipos

    def _consumir(self, *tipos: TipoToken) -> Optional[Token]:
        t = self._actual()
        if t.tipo in tipos:
            # no avanzar más allá del EOF
            if t.tipo != TipoToken.EOF:
                self.pos += 1
            return t
        esperados = " o ".join(x.name for x in tipos)
        self.errores.sintactico(
            f"se esperaba {esperados} pero se encontró "
            f"{t.tipo.name} ('{t.lexema}')",
            pos=t.pos,
        )
        # modo pánico muy suave: avanzar un token para intentar seguir
        if t.tipo != TipoToken.EOF:
            self.pos += 1
        return None

    def _absorber_modificadores(self) -> bool:
        """
        Absorbe silenciosamente tokens que actúan como modificadores
        en posición intermedia y que la gramática no necesita:
          - PREPOSICION_MOD : "de", "desde", "con"
            Ej: "gira 50 de inmediato a juan"  → 'de' se ignora
          - URGENTE en posición intermedia
            Ej: "gira 50 dolares de inmediato a juan" → 'inmediato' activa urgencia
        Devuelve True si se detectó URGENTE (para propagar el flag).
        """
        urgente_detectado = False
        while self._mirar(TipoToken.PREPOSICION_MOD, TipoToken.URGENTE,
                          TipoToken.MODAL):
            if self._mirar(TipoToken.URGENTE):
                urgente_detectado = True
            self.pos += 1
        return urgente_detectado

    # -----------------------------------------------------------------
    # _absorber_contexto: alias de _absorber_modificadores para
    # compatibilidad con el código existente (usa el mismo mecanismo).
    # -----------------------------------------------------------------
    def _absorber_contexto(self) -> bool:
        return self._absorber_modificadores()

    # -----------------------------------------------------------------
    # S -> ModalOpt Verbo ListaT
    # -----------------------------------------------------------------
    # S -> UrgenciaOpt ModalOpt VERBO_TRANSFERIR UrgenciaOpt ListaT
    # UrgenciaOpt -> URGENTE | ε
    #
    # El marcador de urgencia puede aparecer:
    #   ANTES  del verbo: "urgente enviar 100 a juan"
    #   DESPUÉS del verbo: "enviar inmediato 100 a juan"
    #   ANTES Y DESPUÉS: "urgente enviar inmediato 100 a juan"
    # En todos los casos se propaga a TODAS las transferencias.
    # -----------------------------------------------------------------
    def analizar(self) -> list[TransferenciaAST]:
        # UrgenciaOpt antes del verbo (posición canónica del tema extra)
        urgente = self._urgencia_opt()
        self._modal_opt()
        if not urgente:
            urgente = self._urgencia_opt()
            self._modal_opt()
        self._consumir(TipoToken.VERBO_TRANSFERIR)
        # UrgenciaOpt también permitida DESPUÉS del verbo
        # "enviar inmediato a juan 300"
        if self._urgencia_opt():
            urgente = True
        self._modal_opt()   # modal también puede ir aquí
        lista = self._lista_t()
        # Propagar el atributo heredado .urgente a TODAS las transferencias
        for t in lista:
            t.urgente = urgente or t.urgente
        if not self._mirar(TipoToken.EOF):
            extra = self._actual()
            self.errores.sintactico(
                f"tokens sobrantes al final: '{extra.lexema}'",
                pos=extra.pos,
            )
        return lista

    # -----------------------------------------------------------------
    # UrgenciaOpt -> URGENTE | ε
    # -----------------------------------------------------------------
    def _urgencia_opt(self) -> bool:
        if self._mirar(TipoToken.URGENTE):
            self._consumir(TipoToken.URGENTE)
            return True
        return False

    # -----------------------------------------------------------------
    # ModalOpt -> MODAL | ε
    # -----------------------------------------------------------------
    def _modal_opt(self) -> None:
        while self._mirar(TipoToken.MODAL):
            self.pos += 1




    # -----------------------------------------------------------------
    # ListaT  -> Transf ListaT'
    # ListaT' -> 'y' Transf ListaT' | ε
    #
    # La propagación de atributos heredados se hace aquí:
    # ListaT'.{monto,fecha,moneda}_h = Transf.{monto,fecha,moneda}_s
    # -----------------------------------------------------------------
    def _lista_t(self) -> list[TransferenciaAST]:
        # _transf puede devolver múltiples transferencias (una por
        # destinatario adicional detectado en "a X y a Y"), en el
        # orden en que aparecen en la entrada.
        primera_grupo = self._transf(h_monto=None, h_mult=None,
                                     h_moneda=None, h_fecha=None)
        resultado: list[TransferenciaAST] = list(primera_grupo)

        # último estado propagable: tomamos de la ÚLTIMA transferencia
        # del grupo (todas comparten monto/moneda/fecha en este caso).
        ult = primera_grupo[-1]
        ctx_monto  = ult.monto  if ult.monto  is not None else ult.heredado_monto
        ctx_mult   = ult.multiplicador if ult.multiplicador is not None else ult.heredado_mult
        ctx_moneda = ult.moneda if ult.moneda is not None else ult.heredado_moneda
        ctx_fecha  = ult.fecha  if ult.fecha  is not None else ult.heredado_fecha

        # ListaT'
        while self._mirar(TipoToken.CONECTOR_Y):
            self._consumir(TipoToken.CONECTOR_Y)
            grupo = self._transf(
                h_monto=ctx_monto,
                h_mult=ctx_mult,
                h_moneda=ctx_moneda,
                h_fecha=ctx_fecha,
            )
            resultado.extend(grupo)
            ult = grupo[-1]
            # actualizar contexto con la ÚLTIMA transferencia del grupo
            if ult.monto         is not None: ctx_monto  = ult.monto
            if ult.multiplicador is not None: ctx_mult   = ult.multiplicador
            if ult.moneda        is not None: ctx_moneda = ult.moneda
            if ult.fecha         is not None: ctx_fecha  = ult.fecha
        return resultado

    # -----------------------------------------------------------------
    # Transf -> Monto RestoT
    #        |  ListaDest MontoPost?     <-- orden inverso: dest antes monto
    #        |  ListaDest               <-- hereda monto del contexto
    #
    # Devuelve una LISTA de TransferenciaAST porque un "Transf" con
    # varios destinatarios ("a juan y a maria") se expande en una
    # transferencia por destinatario, manteniendo el orden textual.
    # -----------------------------------------------------------------
    def _transf(self, h_monto, h_mult,
                h_moneda, h_fecha) -> list[TransferenciaAST]:
        ast = TransferenciaAST(
            heredado_monto=h_monto,
            heredado_mult=h_mult,
            heredado_moneda=h_moneda,
            heredado_fecha=h_fecha,
        )
        grupo: list[TransferenciaAST] = [ast]

        if self._mirar(TipoToken.NUMERO):
            # Orden estándar: MONTO → destinatario → [moneda] → [fecha]
            self._monto(ast)
            self._resto_t(ast, grupo)

        elif self._mirar(TipoToken.PREPOSICION_A,
                         TipoToken.IDENTIFICADOR):
            # Orden inverso: destinatario → [monto] → [moneda] → [fecha]
            self._lista_dest(ast, grupo)
            # absorber URGENTE/MODAL intercalados tras el destinatario
            if self._absorber_contexto():
                ast.urgente = True
            # intentar leer monto después del destinatario
            if self._mirar(TipoToken.NUMERO):
                self._monto(ast)
                for g in grupo[1:]:
                    if g.monto is None:
                        g.monto = ast.monto
                        g.multiplicador = ast.multiplicador
            # moneda opcional
            if self._mirar(TipoToken.MONEDA):
                m = self._consumir(TipoToken.MONEDA).valor
                for g in grupo:
                    g.moneda = m
            # fecha opcional
            if self._mirar(TipoToken.FECHA):
                f = self._consumir(TipoToken.FECHA).valor
                for g in grupo:
                    g.fecha = f
        else:
            t = self._actual()
            if t.tipo != TipoToken.EOF:
                self.errores.sintactico(
                    f"se esperaba un monto o un destinatario, "
                    f"se encontró '{t.lexema}'",
                    pos=t.pos,
                )
                self.pos += 1
        return grupo

    # -----------------------------------------------------------------
    # Monto -> NUMERO MultOpt
    # -----------------------------------------------------------------
    def _monto(self, ast: TransferenciaAST) -> None:
        t = self._consumir(TipoToken.NUMERO)
        if t is None:
            return
        ast.monto = t.valor
        # MultOpt
        if self._mirar(TipoToken.MULTIPLICADOR):
            mult_tok = self._consumir(TipoToken.MULTIPLICADOR)
            ast.multiplicador = mult_tok.valor

    # -----------------------------------------------------------------
    # RestoT -> Moneda ColaT  |  ColaT
    # ColaT  -> Fecha ListaDest  |  ListaDest FechaOpt
    # -----------------------------------------------------------------
    def _resto_t(self, ast: TransferenciaAST,
                 grupo: list[TransferenciaAST]) -> None:
        # Absorber URGENTE/MODAL intercalados (ej: "50 dolares de inmediato a juan")
        if self._absorber_contexto():
            ast.urgente = True
            for g in grupo[1:]:
                g.urgente = True

        # Moneda opcional al inicio
        if self._mirar(TipoToken.MONEDA):
            ast.moneda = self._consumir(TipoToken.MONEDA).valor

        # Absorber URGENTE/MODAL tras la moneda (ej: "50 dolares de inmediato a juan")
        if self._absorber_contexto():
            ast.urgente = True
            for g in grupo[1:]:
                g.urgente = True

        # ColaT
        if self._mirar(TipoToken.FECHA):
            ast.fecha = self._consumir(TipoToken.FECHA).valor
            self._absorber_contexto()
            self._lista_dest(ast, grupo)
            for g in grupo[1:]:
                if g.monto is None:  g.monto = ast.monto
                if g.multiplicador is None: g.multiplicador = ast.multiplicador
                if g.moneda is None: g.moneda = ast.moneda
                if g.fecha is None:  g.fecha = ast.fecha
        elif self._mirar(TipoToken.PREPOSICION_A):
            self._lista_dest(ast, grupo)
            # FechaOpt
            fecha_final = None
            if self._mirar(TipoToken.FECHA):
                fecha_final = self._consumir(TipoToken.FECHA).valor
                ast.fecha = fecha_final
            # moneda al final permisivo
            if ast.moneda is None and self._mirar(TipoToken.MONEDA):
                ast.moneda = self._consumir(TipoToken.MONEDA).valor
            # propagar a todo el grupo
            for g in grupo[1:]:
                if g.monto is None:  g.monto = ast.monto
                if g.multiplicador is None: g.multiplicador = ast.multiplicador
                if g.moneda is None: g.moneda = ast.moneda
                if fecha_final is not None and g.fecha is None:
                    g.fecha = fecha_final
        else:
            t = self._actual()
            if t.tipo != TipoToken.EOF:
                self.errores.sintactico(
                    f"se esperaba destinatario (preposición 'a') "
                    f"o fecha, se encontró '{t.lexema}'",
                    pos=t.pos,
                )

        # Sincronizar urgente a todo el grupo al final
        # (puede haberse detectado después de crear los clones)
        if ast.urgente:
            for g in grupo:
                g.urgente = True

    # -----------------------------------------------------------------
    # ListaDest  -> 'a' Ident ListaDest'
    # ListaDest' -> 'y' DestResto ListaDest' | ε
    # DestResto  -> 'a' Ident | Ident
    #
    # Si ListaDest produce MÁS DE UN destinatario, cada uno se
    # convierte en una transferencia separada que se añade al
    # 'grupo' pasado por parámetro, preservando el orden.
    # -----------------------------------------------------------------
    def _lista_dest(self, ast: TransferenciaAST,
                    grupo: list[TransferenciaAST]) -> None:
        self._consumir(TipoToken.PREPOSICION_A)
        id_tok = self._consumir(TipoToken.IDENTIFICADOR)
        if id_tok is not None:
            ast.destinatario = id_tok.valor

        # ListaDest'
        while (self._mirar(TipoToken.CONECTOR_Y)
               and self._es_destinatario_adicional()):
            self._consumir(TipoToken.CONECTOR_Y)
            # DestResto
            if self._mirar(TipoToken.PREPOSICION_A):
                self._consumir(TipoToken.PREPOSICION_A)
            id2 = self._consumir(TipoToken.IDENTIFICADOR)
            if id2 is None:
                break
            # clonar AST para el nuevo destinatario y añadirlo
            # al grupo en el mismo orden en que aparece.
            clon = TransferenciaAST(
                monto=ast.monto,
                multiplicador=ast.multiplicador,
                moneda=ast.moneda,
                destinatario=id2.valor,
                fecha=ast.fecha,
                urgente=ast.urgente,        # ← propagar urgencia al clon
                heredado_monto=ast.heredado_monto,
                heredado_mult=ast.heredado_mult,
                heredado_moneda=ast.heredado_moneda,
                heredado_fecha=ast.heredado_fecha,
            )
            grupo.append(clon)

    def _es_destinatario_adicional(self) -> bool:
        """
        Lookahead para decidir si "y ..." introduce un destinatario
        más o una nueva transferencia.
          - "y a <ID>"    → destinatario de la misma transferencia
          - "y <ID>"      → destinatario (tolerante, sin 'a')
          - "y <NUMERO>"  → nueva transferencia independiente
          - "y <FECHA>"   → nueva transferencia (fecha propia)
        """
        if self.pos + 1 >= len(self.tokens):
            return False
        siguiente = self.tokens[self.pos + 1]
        if siguiente.tipo == TipoToken.PREPOSICION_A:
            return True
        if siguiente.tipo == TipoToken.IDENTIFICADOR:
            return True
        return False

    # -----------------------------------------------------------------
    # Variante pública (mantenida por compatibilidad de interfaz)
    # -----------------------------------------------------------------
    def analizar_con_duplicados(self) -> list[TransferenciaAST]:
        """
        Punto de entrada principal. _lista_t ya devuelve los
        duplicados en el orden correcto, por lo que este método
        simplemente delega.
        """
        return self.analizar()
