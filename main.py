"""Punto de entrada de Viajes Aventura."""

import sqlite3
import sys

from datos.conexion import conectar, inicializar
from presentacion.menus import menu_principal


def main() -> None:
    try:
        con = conectar()
    except (OSError, sqlite3.Error):
        print("No se pudo abrir la base de datos del sistema.", file=sys.stderr)
        return
    try:
        inicializar(con)
        menu_principal(con)
    except (OSError, sqlite3.Error):
        print("Ocurrió un error al acceder a la base de datos.", file=sys.stderr)
    finally:
        con.close()


if __name__ == "__main__":
    main()
