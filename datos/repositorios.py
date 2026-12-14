"""Consultas parametrizadas para usuarios y destinos."""

import sqlite3
from datetime import date

from negocio.modelos import Destino, Paquete, Reserva, Usuario


def _usuario_desde_fila(fila: sqlite3.Row) -> Usuario:
    return Usuario(
        id=fila["id"],
        nombre=fila["nombre"],
        email=fila["email"],
        password_hash=bytes(fila["password_hash"]),
        rol=fila["rol"],
    )


def _destino_desde_fila(fila: sqlite3.Row) -> Destino:
    return Destino(
        id=fila["id"],
        nombre=fila["nombre"],
        pais=fila["pais"],
        descripcion=fila["descripcion"],
        costo_base=fila["costo_base"],
    )


def crear_usuario(
    con: sqlite3.Connection,
    nombre: str,
    email: str,
    password_hash: bytes,
    rol: str,
) -> Usuario:
    cursor = con.execute(
        """
        INSERT INTO usuarios (nombre, email, password_hash, rol)
        VALUES (?, ?, ?, ?)
        """,
        (nombre, email, password_hash, rol),
    )
    return Usuario(
        id=cursor.lastrowid,
        nombre=nombre,
        email=email,
        password_hash=password_hash,
        rol=rol,
    )


def obtener_usuario_por_email(
    con: sqlite3.Connection, email: str
) -> Usuario | None:
    fila = con.execute(
        "SELECT id, nombre, email, password_hash, rol FROM usuarios WHERE email = ?",
        (email,),
    ).fetchone()
    return _usuario_desde_fila(fila) if fila is not None else None


def obtener_usuario_por_id(
    con: sqlite3.Connection, usuario_id: int
) -> Usuario | None:
    fila = con.execute(
        "SELECT id, nombre, email, password_hash, rol FROM usuarios WHERE id = ?",
        (usuario_id,),
    ).fetchone()
    return _usuario_desde_fila(fila) if fila is not None else None


def hay_administrador(con: sqlite3.Connection) -> bool:
    fila = con.execute(
        "SELECT 1 FROM usuarios WHERE rol = ? LIMIT 1", ("admin",)
    ).fetchone()
    return fila is not None


def crear_destino(con: sqlite3.Connection, destino: Destino) -> Destino:
    cursor = con.execute(
        """
        INSERT INTO destinos (nombre, pais, descripcion, costo_base)
        VALUES (?, ?, ?, ?)
        """,
        (destino.nombre, destino.pais, destino.descripcion, destino.costo_base),
    )
    return Destino(
        id=cursor.lastrowid,
        nombre=destino.nombre,
        pais=destino.pais,
        descripcion=destino.descripcion,
        costo_base=destino.costo_base,
    )


def listar_destinos(con: sqlite3.Connection) -> list[Destino]:
    filas = con.execute(
        """
        SELECT id, nombre, pais, descripcion, costo_base
        FROM destinos
        ORDER BY id
        """
    ).fetchall()
    return [_destino_desde_fila(fila) for fila in filas]


def obtener_destino(
    con: sqlite3.Connection, destino_id: int
) -> Destino | None:
    fila = con.execute(
        """
        SELECT id, nombre, pais, descripcion, costo_base
        FROM destinos
        WHERE id = ?
        """,
        (destino_id,),
    ).fetchone()
    return _destino_desde_fila(fila) if fila is not None else None


def actualizar_destino(
    con: sqlite3.Connection, destino_id: int, destino: Destino
) -> bool:
    cursor = con.execute(
        """
        UPDATE destinos
        SET nombre = ?, pais = ?, descripcion = ?, costo_base = ?
        WHERE id = ?
        """,
        (
            destino.nombre,
            destino.pais,
            destino.descripcion,
            destino.costo_base,
            destino_id,
        ),
    )
    return cursor.rowcount > 0


def destino_en_paquete(con: sqlite3.Connection, destino_id: int) -> bool:
    fila = con.execute(
        "SELECT 1 FROM paquete_destino WHERE destino_id = ? LIMIT 1",
        (destino_id,),
    ).fetchone()
    return fila is not None


def eliminar_destino(con: sqlite3.Connection, destino_id: int) -> bool:
    cursor = con.execute("DELETE FROM destinos WHERE id = ?", (destino_id,))
    return cursor.rowcount > 0


def crear_paquete(
    con: sqlite3.Connection,
    nombre: str,
    fecha_inicio: date,
    fecha_fin: date,
    cupos: int,
    destino_ids: list[int],
) -> int:
    cursor = con.execute(
        """
        INSERT INTO paquetes (nombre, fecha_inicio, fecha_fin, cupos)
        VALUES (?, ?, ?, ?)
        """,
        (nombre, fecha_inicio.isoformat(), fecha_fin.isoformat(), cupos),
    )
    if cursor.lastrowid is None:
        raise sqlite3.DatabaseError("No se pudo obtener el identificador del paquete.")
    paquete_id = cursor.lastrowid
    con.executemany(
        """
        INSERT INTO paquete_destino (paquete_id, destino_id)
        VALUES (?, ?)
        """,
        [(paquete_id, destino_id) for destino_id in destino_ids],
    )
    return paquete_id


def obtener_paquete(
    con: sqlite3.Connection, paquete_id: int
) -> Paquete | None:
    fila = con.execute(
        """
        SELECT id, nombre, fecha_inicio, fecha_fin, cupos
        FROM paquetes
        WHERE id = ?
        """,
        (paquete_id,),
    ).fetchone()
    if fila is None:
        return None

    filas_destinos = con.execute(
        """
        SELECT d.id, d.nombre, d.pais, d.descripcion, d.costo_base
        FROM destinos AS d
        JOIN paquete_destino AS pd ON pd.destino_id = d.id
        WHERE pd.paquete_id = ?
        ORDER BY d.id
        """,
        (paquete_id,),
    ).fetchall()
    return Paquete(
        id=fila["id"],
        nombre=fila["nombre"],
        fecha_inicio=date.fromisoformat(fila["fecha_inicio"]),
        fecha_fin=date.fromisoformat(fila["fecha_fin"]),
        cupos=fila["cupos"],
        destinos=[_destino_desde_fila(destino) for destino in filas_destinos],
    )


def listar_paquetes(con: sqlite3.Connection) -> list[Paquete]:
    filas = con.execute("SELECT id FROM paquetes ORDER BY id").fetchall()
    paquetes = []
    for fila in filas:
        paquete = obtener_paquete(con, fila["id"])
        if paquete is not None:
            paquetes.append(paquete)
    return paquetes


def crear_reserva(
    con: sqlite3.Connection,
    usuario_id: int,
    paquete_id: int,
    cantidad_personas: int,
    total: float,
) -> int:
    cursor = con.execute(
        """
        INSERT INTO reservas (
            usuario_id, paquete_id, fecha_reserva, cantidad_personas, total
        )
        VALUES (?, ?, date('now'), ?, ?)
        """,
        (usuario_id, paquete_id, cantidad_personas, total),
    )
    if cursor.lastrowid is None:
        raise sqlite3.DatabaseError("No se pudo obtener el identificador de la reserva.")
    return cursor.lastrowid


def descontar_cupos(
    con: sqlite3.Connection, paquete_id: int, cantidad_personas: int
) -> bool:
    cursor = con.execute(
        """
        UPDATE paquetes
        SET cupos = cupos - ?
        WHERE id = ? AND cupos >= ?
        """,
        (cantidad_personas, paquete_id, cantidad_personas),
    )
    return cursor.rowcount == 1


def _reserva_desde_fila(fila: sqlite3.Row) -> Reserva:
    return Reserva(
        id=fila["id"],
        usuario_id=fila["usuario_id"],
        paquete_id=fila["paquete_id"],
        fecha_reserva=date.fromisoformat(fila["fecha_reserva"]),
        cantidad_personas=fila["cantidad_personas"],
        total=fila["total"],
        estado=fila["estado"],
    )


def listar_reservas_usuario(
    con: sqlite3.Connection, usuario_id: int
) -> list[Reserva]:
    filas = con.execute(
        """
        SELECT id, usuario_id, paquete_id, fecha_reserva,
               cantidad_personas, total, estado
        FROM reservas
        WHERE usuario_id = ?
        ORDER BY id DESC
        """,
        (usuario_id,),
    ).fetchall()
    return [_reserva_desde_fila(fila) for fila in filas]


def obtener_reserva(
    con: sqlite3.Connection, reserva_id: int
) -> Reserva | None:
    fila = con.execute(
        """
        SELECT id, usuario_id, paquete_id, fecha_reserva,
               cantidad_personas, total, estado
        FROM reservas
        WHERE id = ?
        """,
        (reserva_id,),
    ).fetchone()
    return _reserva_desde_fila(fila) if fila is not None else None


def marcar_reserva_cancelada(
    con: sqlite3.Connection, reserva_id: int
) -> bool:
    cursor = con.execute(
        """
        UPDATE reservas
        SET estado = ?
        WHERE id = ? AND estado = ?
        """,
        ("cancelada", reserva_id, "confirmada"),
    )
    return cursor.rowcount == 1


def devolver_cupos(
    con: sqlite3.Connection, paquete_id: int, cantidad_personas: int
) -> bool:
    cursor = con.execute(
        "UPDATE paquetes SET cupos = cupos + ? WHERE id = ?",
        (cantidad_personas, paquete_id),
    )
    return cursor.rowcount == 1
