"""Menús de consola de Viajes Aventura."""

import getpass
import sqlite3
from datetime import date

from auxiliares.validaciones import costo_valido, fecha_valida
from negocio import servicios
from negocio.modelos import Destino, Paquete, Usuario

MAX_ENTERO = 2**63 - 1


class FinEntrada(Exception):
    """Señala que la entrada de consola terminó."""


def _leer(mensaje: str) -> str:
    try:
        return input(mensaje).strip()
    except EOFError as error:
        raise FinEntrada from error


def _leer_password(mensaje: str) -> str:
    try:
        return getpass.getpass(mensaje)
    except EOFError as error:
        raise FinEntrada from error


def pedir_entero(
    mensaje: str, minimo: int = 0, maximo: int | None = None
) -> int:
    while True:
        texto = _leer(f"{mensaje}: ")
        if texto.isdigit():
            try:
                valor = int(texto)
            except ValueError:
                valor = -1
            if (
                minimo <= valor <= MAX_ENTERO
                and (maximo is None or valor <= maximo)
            ):
                return valor
        if maximo is None:
            print(f"Ingrese un entero válido mayor o igual a {minimo}.")
        else:
            print(f"Ingrese un número entero entre {minimo} y {maximo}.")


def pedir_texto(mensaje: str) -> str:
    while True:
        texto = _leer(f"{mensaje}: ")
        if texto:
            return texto
        print("El campo no puede estar vacío.")


def _pedir_texto_actual(mensaje: str, actual: str) -> str:
    texto = _leer(f"{mensaje} [{actual}]: ")
    return texto or actual


def _pedir_fecha(mensaje: str) -> date:
    while True:
        texto = _leer(f"{mensaje} (AAAA-MM-DD): ")
        fecha = fecha_valida(texto)
        if fecha is not None:
            return fecha
        print("Fecha inválida. Use el formato AAAA-MM-DD.")


def _pedir_costo(mensaje: str, predeterminado: float | None = None) -> float:
    while True:
        texto = _leer(f"{mensaje}: ").replace(",", ".")
        if not texto and predeterminado is not None:
            return predeterminado
        try:
            costo = float(texto)
        except ValueError:
            print("Ingrese un costo numérico mayor o igual a cero.")
            continue
        if costo_valido(costo):
            return costo
        print("Ingrese un costo finito mayor o igual a cero.")


def _pedir_confirmacion(mensaje: str) -> bool:
    while True:
        respuesta = _leer(f"{mensaje} (s/n): ").lower()
        if respuesta in ("s", "n"):
            return respuesta == "s"
        print("Responda s o n.")


def _mostrar_destinos(destinos: list[Destino]) -> None:
    if not destinos:
        print("No hay destinos registrados.")
        return
    print("\nID | Destino | País | Costo base")
    for destino in destinos:
        print(
            f"{destino.id} | {destino.nombre} | {destino.pais} | "
            f"${destino.costo_base:.2f}"
        )


def _mostrar_paquetes(paquetes: list[Paquete]) -> None:
    if not paquetes:
        print("No hay paquetes registrados.")
        return
    print("\nID | Paquete | Fechas | Costo por persona | Cupos disponibles")
    for paquete in paquetes:
        print(
            f"{paquete.id} | {paquete.nombre} | "
            f"{paquete.fecha_inicio.isoformat()} a {paquete.fecha_fin.isoformat()} | "
            f"${paquete.calcular_costo():.2f} | {paquete.cupos}"
        )


def _registrar(con: sqlite3.Connection) -> None:
    while True:
        nombre = pedir_texto("Nombre")
        email = pedir_texto("Correo electrónico")
        password = _leer_password("Contraseña: ")
        try:
            servicios.registrar_usuario(con, nombre, email, password)
        except ValueError as error:
            print(error)
            continue
        print("Registro completado. Ya puede iniciar sesión.")
        return


def _iniciar_sesion(con: sqlite3.Connection) -> Usuario | None:
    while True:
        email = pedir_texto("Correo electrónico")
        password = _leer_password("Contraseña: ")
        try:
            return servicios.iniciar_sesion(con, email, password)
        except servicios.ErrorAutenticacion:
            print("Credenciales incorrectas.")
            if not _pedir_confirmacion("¿Desea intentarlo nuevamente?"):
                return None


def _menu_cliente(con: sqlite3.Connection, usuario: Usuario) -> None:
    while True:
        print(f"\n=== Menú de cliente: {usuario.nombre} ===")
        print("1. Consultar paquetes")
        print("2. Reservar un paquete")
        print("3. Ver historial de reservas")
        print("4. Cancelar una reserva")
        print("0. Cerrar sesión")
        opcion = pedir_entero("Opción", 0, 4)

        try:
            if opcion == 0:
                return
            if opcion == 1:
                _mostrar_paquetes(servicios.listar_paquetes(con, usuario))
            elif opcion == 2:
                _mostrar_paquetes(servicios.listar_paquetes(con, usuario))
                paquete_id = pedir_entero("ID del paquete", 1)
                personas = pedir_entero("Cantidad de personas", 1)
                total = servicios.reservar(
                    con, usuario.id, paquete_id, personas
                )
                print(f"Reserva confirmada. Total: ${total:.2f}")
            elif opcion == 3:
                reservas = servicios.historial_reservas(con, usuario.id)
                if not reservas:
                    print("No tiene reservas registradas.")
                else:
                    print("\nID | Paquete | Fecha | Personas | Total | Estado")
                    for reserva in reservas:
                        print(
                            f"{reserva.id} | {reserva.paquete_id} | "
                            f"{reserva.fecha_reserva.isoformat()} | "
                            f"{reserva.cantidad_personas} | ${reserva.total:.2f} | "
                            f"{reserva.estado}"
                        )
            elif opcion == 4:
                reserva_id = pedir_entero("ID de la reserva", 1)
                servicios.cancelar_reserva(con, usuario.id, reserva_id)
                print("Reserva cancelada. Los cupos fueron devueltos.")
        except (PermissionError, ValueError) as error:
            print(error)


def _pedir_datos_destino() -> Destino:
    nombre = pedir_texto("Nombre del destino")
    pais = pedir_texto("País")
    descripcion = _leer("Descripción (opcional): ") or None
    costo_base = _pedir_costo("Costo base")
    return Destino(nombre, pais, costo_base, descripcion)


def _crear_destino(con: sqlite3.Connection, usuario: Usuario) -> None:
    while True:
        destino = _pedir_datos_destino()
        try:
            creado = servicios.crear_destino(con, usuario, destino)
        except (PermissionError, ValueError) as error:
            print(error)
            continue
        print(f"Destino creado con ID {creado.id}.")
        return


def _actualizar_destino(con: sqlite3.Connection, usuario: Usuario) -> None:
    destino_id = pedir_entero("ID del destino", 1)
    try:
        actual = servicios.obtener_destino(con, usuario, destino_id)
    except (PermissionError, ValueError) as error:
        print(error)
        return

    nombre = _pedir_texto_actual("Nombre", actual.nombre)
    pais = _pedir_texto_actual("País", actual.pais)
    descripcion_actual = actual.descripcion or ""
    descripcion = _leer(
        f"Descripción [{descripcion_actual}] (Enter conserva el valor): "
    )
    costo_base = _pedir_costo(
        f"Costo base [{actual.costo_base}]", actual.costo_base
    )
    destino = Destino(
        nombre,
        pais,
        costo_base,
        descripcion or actual.descripcion,
    )
    try:
        servicios.actualizar_destino(con, usuario, destino_id, destino)
    except (PermissionError, ValueError) as error:
        print(error)
        return
    print("Destino actualizado.")


def _eliminar_destino(con: sqlite3.Connection, usuario: Usuario) -> None:
    destino_id = pedir_entero("ID del destino", 1)
    if not _pedir_confirmacion("¿Confirma la eliminación?"):
        print("Operación cancelada.")
        return
    try:
        servicios.eliminar_destino(con, usuario, destino_id)
    except (PermissionError, ValueError) as error:
        print(error)
        return
    print("Destino eliminado.")


def _pedir_destinos_paquete(
    con: sqlite3.Connection, usuario: Usuario
) -> list[int] | None:
    destinos = servicios.listar_destinos(con, usuario)
    _mostrar_destinos(destinos)
    if not destinos:
        return None
    ids_validos = {destino.id for destino in destinos}
    while True:
        texto = _leer("IDs de destinos separados por coma: ")
        partes = [parte.strip() for parte in texto.split(",")]
        if not texto or any(not parte.isdigit() for parte in partes):
            print("Ingrese uno o más IDs numéricos separados por comas.")
            continue
        try:
            destino_ids = [int(parte) for parte in partes]
        except ValueError:
            print("Uno o más IDs exceden el rango permitido.")
            continue
        if any(destino_id > MAX_ENTERO for destino_id in destino_ids):
            print("Los IDs deben estar dentro del rango permitido.")
            continue
        if len(set(destino_ids)) != len(destino_ids):
            print("No repita un destino.")
            continue
        if any(destino_id not in ids_validos for destino_id in destino_ids):
            print("Seleccione únicamente IDs de destinos existentes.")
            continue
        return destino_ids


def _crear_paquete(con: sqlite3.Connection, usuario: Usuario) -> None:
    while True:
        nombre = pedir_texto("Nombre del paquete")
        fecha_inicio = _pedir_fecha("Fecha de inicio")
        fecha_fin = _pedir_fecha("Fecha de término")
        cupos = pedir_entero("Cupos", 0)
        try:
            destino_ids = _pedir_destinos_paquete(con, usuario)
        except (PermissionError, ValueError) as error:
            print(error)
            return
        if destino_ids is None:
            return
        paquete = Paquete(nombre, fecha_inicio, fecha_fin, cupos)
        try:
            creado = servicios.crear_paquete(
                con, usuario, paquete, destino_ids
            )
        except (PermissionError, ValueError) as error:
            print(error)
            continue
        print(
            f"Paquete creado con ID {creado.id}. "
            f"Costo calculado por persona: ${creado.calcular_costo():.2f}"
        )
        return


def _menu_administrador(con: sqlite3.Connection, usuario: Usuario) -> None:
    while True:
        print(f"\n=== Menú de administrador: {usuario.nombre} ===")
        print("1. Crear destino")
        print("2. Listar destinos")
        print("3. Modificar destino")
        print("4. Eliminar destino")
        print("5. Crear paquete")
        print("0. Cerrar sesión")
        opcion = pedir_entero("Opción", 0, 5)
        if opcion == 0:
            return
        if opcion == 1:
            _crear_destino(con, usuario)
        elif opcion == 2:
            try:
                _mostrar_destinos(servicios.listar_destinos(con, usuario))
            except (PermissionError, ValueError) as error:
                print(error)
        elif opcion == 3:
            _actualizar_destino(con, usuario)
        elif opcion == 4:
            _eliminar_destino(con, usuario)
        elif opcion == 5:
            _crear_paquete(con, usuario)


def menu_principal(con: sqlite3.Connection) -> None:
    """Muestra el menú inicial y dirige al flujo según el rol."""
    try:
        while True:
            print("\n=== Viajes Aventura ===")
            print("1. Registrarse")
            print("2. Iniciar sesión")
            print("0. Salir")
            opcion = pedir_entero("Opción", 0, 2)
            if opcion == 0:
                print("Hasta pronto.")
                return
            if opcion == 1:
                _registrar(con)
            else:
                usuario = _iniciar_sesion(con)
                if usuario is None:
                    continue
                if usuario.rol == "admin":
                    _menu_administrador(con, usuario)
                else:
                    _menu_cliente(con, usuario)
    except FinEntrada:
        print("\nEntrada finalizada. Hasta pronto.")
