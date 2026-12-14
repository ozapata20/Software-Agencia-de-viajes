"""Crea el primer administrador usando una contraseña del entorno."""

import os
import sqlite3
import sys

from datos.conexion import conectar, inicializar
from negocio.servicios import crear_administrador_inicial


def main() -> int:
    password = os.environ.get("VIAJES_ADMIN_PASSWORD")
    if not password:
        print(
            "Defina la variable de entorno VIAJES_ADMIN_PASSWORD antes de continuar.",
            file=sys.stderr,
        )
        return 1

    nombre = input("Nombre del administrador: ").strip()
    email = input("Correo del administrador: ").strip()
    con = conectar()
    try:
        inicializar(con)
        crear_administrador_inicial(con, nombre, email, password)
    except ValueError as error:
        print(f"No se pudo crear el administrador: {error}", file=sys.stderr)
        return 1
    except sqlite3.Error:
        print("No se pudo guardar el administrador en la base de datos.", file=sys.stderr)
        return 1
    finally:
        con.close()

    print("Administrador creado correctamente.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
