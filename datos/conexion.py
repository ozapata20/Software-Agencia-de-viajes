"""Conexión y esquema de la base de datos SQLite."""

import sqlite3


def conectar(ruta: str = "viajes.db") -> sqlite3.Connection:
    """Abre la base de datos y habilita las claves foráneas."""
    con = sqlite3.connect(ruta)
    con.execute("PRAGMA foreign_keys = ON")
    con.row_factory = sqlite3.Row
    return con


def inicializar(con: sqlite3.Connection) -> None:
    """Crea las tablas del sistema si todavía no existen."""
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash BLOB NOT NULL,
            rol TEXT NOT NULL DEFAULT 'cliente'
                CHECK (rol IN ('cliente', 'admin'))
        );
        CREATE TABLE IF NOT EXISTS destinos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            pais TEXT NOT NULL,
            descripcion TEXT,
            costo_base REAL NOT NULL CHECK (costo_base >= 0)
        );
        CREATE TABLE IF NOT EXISTS paquetes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            fecha_inicio TEXT NOT NULL,
            fecha_fin TEXT NOT NULL,
            cupos INTEGER NOT NULL CHECK (cupos >= 0)
        );
        CREATE TABLE IF NOT EXISTS paquete_destino (
            paquete_id INTEGER NOT NULL
                REFERENCES paquetes(id) ON DELETE CASCADE,
            destino_id INTEGER NOT NULL REFERENCES destinos(id),
            PRIMARY KEY (paquete_id, destino_id)
        );
        CREATE TABLE IF NOT EXISTS reservas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
            paquete_id INTEGER NOT NULL REFERENCES paquetes(id),
            fecha_reserva TEXT NOT NULL,
            cantidad_personas INTEGER NOT NULL
                CHECK (cantidad_personas > 0),
            total REAL NOT NULL,
            estado TEXT NOT NULL DEFAULT 'confirmada'
        );
        """
    )
    con.commit()
