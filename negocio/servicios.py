"""Servicios de autenticación y gestión de destinos."""

import logging
import math
import sqlite3
import time
from datetime import date

import bcrypt

from auxiliares.validaciones import (
    costo_valido,
    email_valido,
    password_valida,
    texto_valido,
)
from datos import repositorios
from negocio.modelos import Destino, Paquete, Reserva, Usuario

MAX_INTENTOS_LOGIN = 5
DURACION_BLOQUEO_SEGUNDOS = 5 * 60
_intentos_fallidos: dict[str, int] = {}
_bloqueos_temporales: dict[str, float] = {}
_logger = logging.getLogger(__name__)

# Evita omitir la verificación bcrypt cuando el correo no existe.
_HASH_FALSO = bcrypt.hashpw(b"", bcrypt.gensalt())


class ErrorAutenticacion(Exception):
    """Error genérico para credenciales incorrectas o bloqueo temporal."""


def hashear(password: str) -> bytes:
    if not password_valida(password):
        raise ValueError(
            "La contraseña debe tener al menos 8 caracteres, incluir letras "
            "y números, y ocupar como máximo 72 bytes."
        )
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())


def verificar(password: str, hash_guardado: bytes) -> bool:
    if not isinstance(password, str):
        return False
    try:
        password_bytes = password.encode("utf-8")
    except UnicodeEncodeError:
        return False
    if len(password_bytes) > 72:
        return False
    return bcrypt.checkpw(password_bytes, hash_guardado)


def _validar_datos_usuario(
    nombre: str, email: str, password: str
) -> tuple[str, str]:
    if not texto_valido(nombre):
        raise ValueError("El nombre no puede estar vacío.")
    if not isinstance(email, str) or not email_valido(email.strip()):
        raise ValueError("El correo electrónico no tiene un formato válido.")
    if not password_valida(password):
        raise ValueError(
            "La contraseña debe tener al menos 8 caracteres, incluir letras "
            "y números, y ocupar como máximo 72 bytes."
        )
    return nombre.strip(), email.strip().lower()


def registrar_usuario(
    con: sqlite3.Connection, nombre: str, email: str, password: str
) -> Usuario:
    nombre, email = _validar_datos_usuario(nombre, email, password)
    try:
        usuario = repositorios.crear_usuario(
            con, nombre, email, hashear(password), "cliente"
        )
        con.commit()
        return usuario
    except sqlite3.IntegrityError:
        con.rollback()
        raise ValueError(
            "Ya existe un usuario registrado con ese correo."
        ) from None


def crear_administrador_inicial(
    con: sqlite3.Connection, nombre: str, email: str, password: str
) -> Usuario:
    nombre, email = _validar_datos_usuario(nombre, email, password)
    password_hash = hashear(password)
    con.execute("BEGIN IMMEDIATE")
    if repositorios.hay_administrador(con):
        con.rollback()
        raise ValueError("Ya existe un administrador configurado.")
    try:
        usuario = repositorios.crear_usuario(
            con, nombre, email, password_hash, "admin"
        )
        con.commit()
        return usuario
    except sqlite3.IntegrityError:
        con.rollback()
        raise ValueError(
            "Ya existe un usuario registrado con ese correo."
        ) from None


def iniciar_sesion(
    con: sqlite3.Connection, email: str, password: str
) -> Usuario:
    correo = email.strip().lower() if isinstance(email, str) else ""
    ahora = time.monotonic()
    bloqueado_hasta = _bloqueos_temporales.get(correo)
    if bloqueado_hasta is not None and ahora < bloqueado_hasta:
        raise ErrorAutenticacion("Credenciales incorrectas")
    if bloqueado_hasta is not None:
        _bloqueos_temporales.pop(correo, None)
        _intentos_fallidos.pop(correo, None)

    usuario = repositorios.obtener_usuario_por_email(con, correo)
    hash_guardado = usuario.password_hash if usuario is not None else _HASH_FALSO
    clave_correcta = verificar(password, hash_guardado)
    if usuario is None or not clave_correcta:
        intentos = _intentos_fallidos.get(correo, 0) + 1
        if intentos >= MAX_INTENTOS_LOGIN:
            _intentos_fallidos.pop(correo, None)
            _bloqueos_temporales[correo] = (
                time.monotonic() + DURACION_BLOQUEO_SEGUNDOS
            )
            _logger.warning(
                "Inicio de sesión bloqueado temporalmente tras %s fallos.",
                MAX_INTENTOS_LOGIN,
            )
        else:
            _intentos_fallidos[correo] = intentos
            _logger.warning(
                "Inicio de sesión fallido (%s de %s intentos).",
                intentos,
                MAX_INTENTOS_LOGIN,
            )
        raise ErrorAutenticacion("Credenciales incorrectas")

    _intentos_fallidos.pop(correo, None)
    _bloqueos_temporales.pop(correo, None)
    return usuario


def _exigir_administrador(
    con: sqlite3.Connection, usuario: Usuario
) -> Usuario:
    if not isinstance(usuario, Usuario) or type(usuario.id) is not int:
        raise PermissionError("Acceso denegado: se requiere rol de administrador.")
    usuario_actual = repositorios.obtener_usuario_por_id(con, usuario.id)
    if usuario_actual is None or usuario_actual.rol != "admin":
        raise PermissionError("Acceso denegado: se requiere rol de administrador.")
    return usuario_actual


def _validar_id_destino(destino_id: int) -> None:
    _validar_id_positivo(destino_id, "destino")


def _validar_id_positivo(identificador: int, recurso: str) -> None:
    if type(identificador) is not int or identificador < 1:
        raise ValueError(
            f"El identificador del {recurso} debe ser un entero positivo."
        )


def _validar_destino(destino: Destino) -> Destino:
    if not isinstance(destino, Destino):
        raise ValueError("Los datos del destino no son válidos.")
    if not texto_valido(destino.nombre):
        raise ValueError("El nombre del destino no puede estar vacío.")
    if not texto_valido(destino.pais):
        raise ValueError("El país del destino no puede estar vacío.")
    if destino.descripcion is not None and not isinstance(destino.descripcion, str):
        raise ValueError("La descripción del destino debe ser texto.")
    if not costo_valido(destino.costo_base):
        raise ValueError("El costo base debe ser un número mayor o igual a cero.")
    try:
        costo_base = float(destino.costo_base)
    except OverflowError:
        raise ValueError("El costo base no es válido.") from None
    if not math.isfinite(costo_base):
        raise ValueError("El costo base no es válido.")
    descripcion = destino.descripcion.strip() if destino.descripcion else None
    return Destino(
        nombre=destino.nombre.strip(),
        pais=destino.pais.strip(),
        descripcion=descripcion or None,
        costo_base=costo_base,
    )


def crear_destino(
    con: sqlite3.Connection, usuario: Usuario, destino: Destino
) -> Destino:
    _exigir_administrador(con, usuario)
    destino_validado = _validar_destino(destino)
    resultado = repositorios.crear_destino(con, destino_validado)
    con.commit()
    return resultado


def listar_destinos(
    con: sqlite3.Connection, usuario: Usuario
) -> list[Destino]:
    _exigir_administrador(con, usuario)
    return repositorios.listar_destinos(con)


def obtener_destino(
    con: sqlite3.Connection, usuario: Usuario, destino_id: int
) -> Destino:
    _exigir_administrador(con, usuario)
    _validar_id_destino(destino_id)
    destino = repositorios.obtener_destino(con, destino_id)
    if destino is None:
        raise ValueError("No se encontró el destino solicitado.")
    return destino


def actualizar_destino(
    con: sqlite3.Connection,
    usuario: Usuario,
    destino_id: int,
    destino: Destino,
) -> Destino:
    _exigir_administrador(con, usuario)
    _validar_id_destino(destino_id)
    destino_validado = _validar_destino(destino)
    if not repositorios.actualizar_destino(con, destino_id, destino_validado):
        raise ValueError("No se encontró el destino solicitado.")
    con.commit()
    resultado = repositorios.obtener_destino(con, destino_id)
    if resultado is None:
        raise RuntimeError("No se pudo recuperar el destino actualizado.")
    return resultado


def eliminar_destino(
    con: sqlite3.Connection, usuario: Usuario, destino_id: int
) -> None:
    _exigir_administrador(con, usuario)
    _validar_id_destino(destino_id)
    if repositorios.obtener_destino(con, destino_id) is None:
        raise ValueError("No se encontró el destino solicitado.")
    if repositorios.destino_en_paquete(con, destino_id):
        raise ValueError(
            "No se puede eliminar el destino porque pertenece a uno o más paquetes."
        )
    try:
        eliminado = repositorios.eliminar_destino(con, destino_id)
        if not eliminado:
            raise ValueError("No se encontró el destino solicitado.")
        con.commit()
    except sqlite3.IntegrityError:
        con.rollback()
        raise ValueError(
            "No se puede eliminar el destino porque pertenece a uno o más paquetes."
        ) from None


def _validar_paquete(
    paquete: Paquete, destino_ids: list[int]
) -> tuple[str, date, date, int, list[int]]:
    if not isinstance(paquete, Paquete) or not texto_valido(paquete.nombre):
        raise ValueError("El nombre del paquete no puede estar vacío.")
    if type(paquete.fecha_inicio) is not date or type(paquete.fecha_fin) is not date:
        raise ValueError("Las fechas del paquete deben ser fechas válidas.")
    if paquete.fecha_fin <= paquete.fecha_inicio:
        raise ValueError("La fecha de término debe ser posterior a la de inicio.")
    if type(paquete.cupos) is not int or paquete.cupos < 0:
        raise ValueError("Los cupos deben ser un entero mayor o igual a cero.")
    if not isinstance(destino_ids, list) or not destino_ids:
        raise ValueError("El paquete debe incluir al menos un destino.")
    if any(type(destino_id) is not int or destino_id < 1 for destino_id in destino_ids):
        raise ValueError("Los identificadores de destino deben ser enteros positivos.")
    if len(set(destino_ids)) != len(destino_ids):
        raise ValueError("No se puede repetir un destino en el paquete.")
    return (
        paquete.nombre.strip(),
        paquete.fecha_inicio,
        paquete.fecha_fin,
        paquete.cupos,
        destino_ids,
    )


def crear_paquete(
    con: sqlite3.Connection,
    usuario: Usuario,
    paquete: Paquete,
    destino_ids: list[int],
) -> Paquete:
    _exigir_administrador(con, usuario)
    nombre, fecha_inicio, fecha_fin, cupos, destino_ids = _validar_paquete(
        paquete, destino_ids
    )
    con.execute("BEGIN IMMEDIATE")
    try:
        _exigir_administrador(con, usuario)
        destinos = []
        for destino_id in destino_ids:
            destino = repositorios.obtener_destino(con, destino_id)
            if destino is None:
                raise ValueError(f"No se encontró el destino con ID {destino_id}.")
            destinos.append(destino)
        paquete_id = repositorios.crear_paquete(
            con, nombre, fecha_inicio, fecha_fin, cupos, destino_ids
        )
        con.commit()
        return Paquete(
            id=paquete_id,
            nombre=nombre,
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
            cupos=cupos,
            destinos=destinos,
        )
    except Exception:
        con.rollback()
        raise


def _exigir_cliente_por_id(
    con: sqlite3.Connection, usuario_id: int
) -> Usuario:
    if type(usuario_id) is not int or usuario_id < 1:
        raise ValueError("El identificador del usuario no es válido.")
    usuario = repositorios.obtener_usuario_por_id(con, usuario_id)
    if usuario is None or usuario.rol != "cliente":
        raise PermissionError("Acceso denegado: se requiere una cuenta de cliente.")
    return usuario


def listar_paquetes(con: sqlite3.Connection, usuario: Usuario) -> list[Paquete]:
    if not isinstance(usuario, Usuario) or type(usuario.id) is not int:
        raise PermissionError("Acceso denegado: se requiere una cuenta de cliente.")
    _exigir_cliente_por_id(con, usuario.id)
    return repositorios.listar_paquetes(con)


def reservar(
    con: sqlite3.Connection,
    usuario_id: int,
    paquete_id: int,
    cantidad_personas: int,
) -> float:
    _validar_id_positivo(paquete_id, "paquete")
    if type(cantidad_personas) is not int or cantidad_personas < 1:
        raise ValueError("La cantidad de personas debe ser un entero positivo.")

    con.execute("BEGIN IMMEDIATE")
    try:
        _exigir_cliente_por_id(con, usuario_id)
        paquete = repositorios.obtener_paquete(con, paquete_id)
        if paquete is None:
            raise ValueError("No se encontró el paquete solicitado.")
        if not paquete.hay_disponibilidad(cantidad_personas):
            raise ValueError("No hay cupos suficientes para esa reserva.")
        total = paquete.calcular_costo() * cantidad_personas
        repositorios.crear_reserva(
            con, usuario_id, paquete_id, cantidad_personas, total
        )
        if not repositorios.descontar_cupos(
            con, paquete_id, cantidad_personas
        ):
            raise ValueError("No hay cupos suficientes para esa reserva.")
        con.commit()
        return total
    except Exception:
        con.rollback()
        raise


def historial_reservas(
    con: sqlite3.Connection, usuario_id: int
) -> list[Reserva]:
    _exigir_cliente_por_id(con, usuario_id)
    return repositorios.listar_reservas_usuario(con, usuario_id)


def cancelar_reserva(
    con: sqlite3.Connection, usuario_id: int, reserva_id: int
) -> None:
    _validar_id_positivo(reserva_id, "reserva")
    con.execute("BEGIN IMMEDIATE")
    try:
        _exigir_cliente_por_id(con, usuario_id)
        reserva = repositorios.obtener_reserva(con, reserva_id)
        if reserva is None:
            raise ValueError("No se encontró la reserva solicitada.")
        if reserva.usuario_id != usuario_id:
            raise PermissionError("No puedes cancelar una reserva de otro usuario.")
        if reserva.estado != "confirmada":
            raise ValueError("La reserva ya está cancelada.")
        if not repositorios.marcar_reserva_cancelada(con, reserva_id):
            raise ValueError("La reserva ya está cancelada.")
        if not repositorios.devolver_cupos(
            con, reserva.paquete_id, reserva.cantidad_personas
        ):
            raise sqlite3.DatabaseError("No se pudieron devolver los cupos.")
        con.commit()
    except Exception:
        con.rollback()
        raise
