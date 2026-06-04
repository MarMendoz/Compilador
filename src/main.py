"""
=====================================================================
MÓDULO: main.py
=====================================================================
Programa principal: permite ejecutar el compilador sobre una lista
de frases de prueba y/o sobre frases ingresadas interactivamente.

Uso:
    python main.py              # ejecuta los ejemplos del enunciado
    python main.py --repl       # entra al modo interactivo
    python main.py "enviar 100 mil a juan mañana"
=====================================================================
"""

import sys
from datetime import date

from compilador import Compilador, imprimir_traza


# Fecha fija para que la salida de los ejemplos sea determinista
FECHA_REFERENCIA = date(2026, 4, 20)


EJEMPLOS_DEL_ENUNCIADO = [
    "transferir 150000 gs a juan mañana",
    "mandale 100 mil a maria y a pedro",
    "envair 50000 a pedro oy",               # con errores léxicos
    "quiero enviar 200000 a ana hoy",
    "enviar 100000 a juan mañana y a maria", # propagación h/s
]

EJEMPLOS_EXTRA = [
    "pasale 50 mil guaranies a carlos",
    "transferi 2 millones a mariana ayer",
    "envia 100 a lucas y 500 a diego",       # dos transferencias
    "transferiir 75.000 a sofia oy",         # verbo con typo + fecha con typo
    "mandar 10 k a javi",                    # multiplicador 'k'
    "girar 300 usd a pedro manana",          # moneda dolares
    "por favor enviar 25000 a juan",         # modal compuesto
]

EJEMPLOS_EXTENSION = [
    # tema extra: establecer urgencia
    "urgente enviar 10000 a juan",                   # enunciado del tema extra
    "urgente quiero enviar 50000 a maria mañana",    # urgente + modal
    "urgente mandale 20 mil a juan y a maria",       # urgente propagado
    "urjente enviar 5000 a pedro",                   # typo de urgente
    "urge enviar 8000 a sofia",                      # variante 'urge'
    # cota numérica
    "enviar 1000000 a juan",                         # cota límite (válido)
    "enviar 5000000 a juan",                         # cota excedida (error semántico)
]


def correr(frases: list[str], verbose: bool = True) -> None:
    comp = Compilador(umbral_correccion=2,
                      fecha_referencia=FECHA_REFERENCIA)
    for frase in frases:
        res = comp.compilar(frase)
        if verbose:
            imprimir_traza(res)
        else:
            estado = "OK" if res.ok else "ERR"
            print(f"[{estado}] {frase!r}")
            print(res.salida)
            if res.errores.errores:
                print(res.errores.reporte())
            print()


def repl() -> None:
    comp = Compilador(umbral_correccion=2,
                      fecha_referencia=FECHA_REFERENCIA)
    print("Procesador de instrucciones financieras")
    print("Escriba una instrucción (o 'salir' para terminar).")
    while True:
        try:
            linea = input(">> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not linea or linea.lower() in {"salir", "exit", "quit"}:
            break
        res = comp.compilar(linea)
        imprimir_traza(res)


def main() -> None:
    args = sys.argv[1:]
    if not args:
        print("╔══════════════════════════════════════════════════════════════════════╗")
        print("║  EJEMPLOS DEL ENUNCIADO                                              ║")
        print("╚══════════════════════════════════════════════════════════════════════╝")
        correr(EJEMPLOS_DEL_ENUNCIADO)
        print("\n\n")
        print("╔══════════════════════════════════════════════════════════════════════╗")
        print("║  EJEMPLOS ADICIONALES (cobertura extendida)                          ║")
        print("╚══════════════════════════════════════════════════════════════════════╝")
        correr(EJEMPLOS_EXTRA)
        print("\n\n")
        print("╔══════════════════════════════════════════════════════════════════════╗")
        print("║  EXTENSIÓN — TEMA EXTRA: URGENCIA + COTA NUMÉRICA                    ║")
        print("╚══════════════════════════════════════════════════════════════════════╝")
        correr(EJEMPLOS_EXTENSION)
    elif args[0] == "--repl":
        repl()
    elif args[0] == "--resumen":
        correr(EJEMPLOS_DEL_ENUNCIADO + EJEMPLOS_EXTRA + EJEMPLOS_EXTENSION,
               verbose=False)
    else:
        correr([" ".join(args)])


if __name__ == "__main__":
    main()
