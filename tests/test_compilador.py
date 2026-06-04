"""
=====================================================================
MÓDULO: test_compilador.py
=====================================================================
Batería de casos de prueba.
=====================================================================
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from datetime import date
from compilador import Compilador

FECHA_REF = date(2026, 4, 20)
HOY      = "2026-04-20"
MANANA   = "2026-04-21"
AYER     = "2026-04-19"


# helper: construir el dict esperado con priority por defecto NORMAL
def t(amount, recipient, date_iso=HOY, currency="PYG", priority="NORMAL"):
    return {"amount": amount, "currency": currency,
            "recipient": recipient, "date": date_iso, "priority": priority}


CASOS = [
    # ---------- casos del enunciado -----------------------------------
    {"id": "enunciado-1",
     "entrada": "transferir 150000 gs a juan mañana",
     "esperado": [t(150000, "Juan", MANANA)]},
    {"id": "enunciado-2",
     "entrada": "mandale 100 mil a maria y a pedro",
     "esperado": [t(100000, "Maria"), t(100000, "Pedro")]},
    {"id": "enunciado-3-typos",
     "entrada": "envair 50000 a pedro oy",
     "esperado": [t(50000, "Pedro")]},
    {"id": "enunciado-4",
     "entrada": "quiero enviar 200000 a ana hoy",
     "esperado": [t(200000, "Ana")]},

    # ---------- propagación de atributos heredados --------------------
    {"id": "propagacion-h",
     "entrada": "enviar 100000 a juan mañana y a maria",
     "esperado": [t(100000, "Juan", MANANA), t(100000, "Maria", MANANA)]},

    # ---------- variantes de expresión --------------------------------
    {"id": "multiplicador-mil",
     "entrada": "pasale 50 mil guaranies a carlos",
     "esperado": [t(50000, "Carlos")]},
    {"id": "multiplicador-millon",
     "entrada": "transferi 1 millon a mariana ayer",
     "esperado": [t(1000000, "Mariana", AYER)]},
    {"id": "separador-puntos",
     "entrada": "enviar 75.000 a sofia hoy",
     "esperado": [t(75000, "Sofia")]},
    {"id": "multiplicador-k",
     "entrada": "mandar 10 k a javi",
     "esperado": [t(10000, "Javi")]},
    {"id": "moneda-usd",
     "entrada": "girar 300 usd a pedro mañana",
     "esperado": [t(300, "Pedro", MANANA, currency="USD")]},
    {"id": "dos-transferencias",
     "entrada": "envia 100 a lucas y 500 a diego",
     "esperado": [t(100, "Lucas"), t(500, "Diego")]},
    {"id": "typos-combinados",
     "entrada": "transferiir 75000 a sofia oy",
     "esperado": [t(75000, "Sofia")]},
    {"id": "modal-compuesto",
     "entrada": "por favor enviar 25000 a juan",
     "esperado": [t(25000, "Juan")]},

    # ===================================================================
    # EXTENSIÓN: tema extra "Establecer urgencia"
    # ===================================================================
    {"id": "urgente-tema-extra",
     "entrada": "urgente enviar 10000 a juan",
     "esperado": [t(10000, "Juan", priority="URGENT")]},
    {"id": "urgente-con-modal",
     "entrada": "urgente quiero enviar 50000 a maria mañana",
     "esperado": [t(50000, "Maria", MANANA, priority="URGENT")]},
    {"id": "urgente-multiples",
     "entrada": "urgente mandale 20 mil a juan y a maria",
     "esperado": [t(20000, "Juan", priority="URGENT"),
                  t(20000, "Maria", priority="URGENT")]},
    {"id": "urgente-typo",
     "entrada": "urjente enviar 5000 a pedro",
     "esperado": [t(5000, "Pedro", priority="URGENT")]},
    {"id": "urgente-variante",
     "entrada": "urge enviar 8000 a sofia",
     "esperado": [t(8000, "Sofia", priority="URGENT")]},

    # ===================================================================
    # EXTENSIÓN: cota numérica (rango [1, 1.000.000])
    # ===================================================================
    {"id": "cota-limite",
     "entrada": "enviar 1000000 a juan",
     "esperado": [t(1000000, "Juan")]},
    {"id": "cota-excedida",
     "entrada": "enviar 5000000 a juan",
     "esperado": [t(5000000, "Juan")],
     "espera_error_cota": True},
]


def run_tests() -> int:
    comp = Compilador(fecha_referencia=FECHA_REF)
    fallos = 0

    for c in CASOS:
        res = comp.compilar(c["entrada"])
        obtenido = [tr.to_dict() for tr in res.transfers]
        ok = obtenido == c["esperado"]

        # validación adicional: cota excedida debe producir error semántico
        if c.get("espera_error_cota"):
            mensajes = [str(e) for e in res.errores.errores]
            if not any("fuera del rango" in m for m in mensajes):
                ok = False

        marca = "✓" if ok else "✗"
        print(f" {marca} [{c['id']}] {c['entrada']!r}")
        if not ok:
            fallos += 1
            print(f"     ESPERADO: {c['esperado']}")
            print(f"     OBTENIDO: {obtenido}")
            if res.errores.errores:
                print(f"     ERRORES : {res.errores.reporte()}")

    total = len(CASOS)
    print()
    print(f"Resultado: {total - fallos}/{total} pruebas OK, {fallos} fallos")
    return fallos


if __name__ == "__main__":
    sys.exit(run_tests())
