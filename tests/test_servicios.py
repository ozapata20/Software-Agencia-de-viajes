"""Pruebas de autenticación y gestión de destinos."""

import secrets
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from auxiliares.validaciones import fecha_valida
from datos.conexion import conectar, inicializar
from negocio import servicios
from negocio.modelos import Destino, Paquete


def _generar_password() -> str:
    return secrets.token_urlsafe(16) + "A1"


def _generar_password_corta() -> str:
    return secrets.token_hex(2) + "A"


class ServiciosTests(unittest.TestCase):
    def setUp(self) -> None:
        self.con = conectar(":memory:")
        inicializar(self.con)
        servicios._intentos_fallidos.clear()
        servicios._bloqueos_temporales.clear()

    def tearDown(self) -> None:
        self.con.close()
        servicios._intentos_fallidos.clear()
        servicios._bloqueos_temporales.clear()

    def test_registro_normaliza_correo_y_autentica(self) -> None:
        password = _generar_password()
        usuario = servicios.registrar_usuario(
            self.con, "  Ana  ", " ANA@EXAMPLE.COM ", password
        )

        self.assertEqual(usuario.email, "ana@example.com")
        self.assertEqual(usuario.nombre, "Ana")
        self.assertEqual(usuario.rol, "cliente")
        self.assertNotEqual(usuario.password_hash, password.encode("utf-8"))
        hash_guardado = self.con.execute(
            "SELECT password_hash FROM usuarios WHERE id = ?", (usuario.id,)
        ).fetchone()["password_hash"]
        self.assertNotEqual(hash_guardado, password.encode("utf-8"))
        self.assertEqual(
            servicios.iniciar_sesion(
                self.con, "ana@example.com", password
            ).id,
            usuario.id,
        )

    def test_quinto_fallo_bloquea_login_con_error_generico(self) -> None:
        password = _generar_password()
        password_incorrecta = _generar_password()
        servicios.registrar_usuario(
            self.con, "Ana", "ana@example.com", password
        )
        with patch.object(servicios.time, "monotonic", return_value=100.0):
            with patch.object(servicios, "verificar", return_value=False):
                for _ in range(servicios.MAX_INTENTOS_LOGIN):
                    with self.assertRaisesRegex(
                        servicios.ErrorAutenticacion,
                        "^Credenciales incorrectas$",
                    ):
                        servicios.iniciar_sesion(
                            self.con, "ana@example.com", password_incorrecta
                        )
                self.assertEqual(
                    servicios._bloqueos_temporales["ana@example.com"],
                    100.0 + servicios.DURACION_BLOQUEO_SEGUNDOS,
                )
                with self.assertRaisesRegex(
                    servicios.ErrorAutenticacion,
                    "^Credenciales incorrectas$",
                ):
                    servicios.iniciar_sesion(
                        self.con, "ana@example.com", password
                    )

    def test_registro_rechaza_correo_duplicado_y_clave_invalida(self) -> None:
        password = _generar_password()
        servicios.registrar_usuario(
            self.con, "Ana", "ana@example.com", password
        )

        with self.assertRaisesRegex(ValueError, "formato válido"):
            servicios.registrar_usuario(
                self.con, "Luis", "correo-invalido", password
            )
        with self.assertRaisesRegex(ValueError, "al menos 8 caracteres"):
            servicios.registrar_usuario(
                self.con, "Luis", "luis@example.com", _generar_password_corta()
            )
        with self.assertRaisesRegex(ValueError, "Ya existe"):
            servicios.registrar_usuario(
                self.con, "Ana", "ANA@example.com", password
            )

    def test_crud_destinos_requiere_admin_y_protege_relaciones(self) -> None:
        password_admin = _generar_password()
        password_cliente = _generar_password()
        admin = servicios.crear_administrador_inicial(
            self.con, "Admin", "admin@example.com", password_admin
        )
        with self.assertRaisesRegex(ValueError, "Ya existe un administrador"):
            servicios.crear_administrador_inicial(
                self.con, "Otro admin", "otro@example.com", _generar_password()
            )
        cliente = servicios.registrar_usuario(
            self.con, "Cliente", "cliente@example.com", password_cliente
        )
        destino = servicios.crear_destino(
            self.con,
            admin,
            Destino("  Valle  ", "  Chile ", 120.0, "  Paisaje  "),
        )
        texto_de_prueba = "'; DROP TABLE destinos;--"
        destino_seguro = servicios.crear_destino(
            self.con, admin, Destino(texto_de_prueba, "Chile", 10.0)
        )
        self.assertEqual(destino_seguro.nombre, texto_de_prueba)
        self.assertIsNotNone(
            self.con.execute(
                "SELECT name FROM sqlite_master WHERE type = ? AND name = ?",
                ("table", "destinos"),
            ).fetchone()
        )
        servicios.eliminar_destino(self.con, admin, destino_seguro.id)
        self.assertEqual(destino.nombre, "Valle")
        self.assertEqual(destino.pais, "Chile")
        self.assertEqual(destino.descripcion, "Paisaje")
        self.assertEqual(len(servicios.listar_destinos(self.con, admin)), 1)

        actualizado = servicios.actualizar_destino(
            self.con,
            admin,
            destino.id,
            Destino("Valle Sur", "Chile", 150.0),
        )
        self.assertEqual(actualizado.costo_base, 150.0)
        with self.assertRaises(PermissionError):
            servicios.crear_destino(
                self.con, cliente, Destino("Costa", "Chile", 50.0)
            )

        self.con.execute(
            """
            INSERT INTO paquetes (nombre, fecha_inicio, fecha_fin, cupos)
            VALUES (?, ?, ?, ?)
            """,
            ("Paquete", date(2027, 1, 1).isoformat(), date(2027, 1, 2).isoformat(), 2),
        )
        paquete_id = self.con.execute(
            "SELECT id FROM paquetes"
        ).fetchone()["id"]
        self.con.execute(
            "INSERT INTO paquete_destino (paquete_id, destino_id) VALUES (?, ?)",
            (paquete_id, destino.id),
        )
        self.con.commit()

        with self.assertRaisesRegex(ValueError, "pertenece"):
            servicios.eliminar_destino(self.con, admin, destino.id)
        self.assertIsNotNone(
            servicios.obtener_destino(self.con, admin, destino.id)
        )
        self.con.execute(
            "DELETE FROM paquete_destino WHERE paquete_id = ? AND destino_id = ?",
            (paquete_id, destino.id),
        )
        self.con.commit()
        servicios.eliminar_destino(self.con, admin, destino.id)
        self.assertIsNone(
            self.con.execute(
                "SELECT id FROM destinos WHERE id = ?", (destino.id,)
            ).fetchone()
        )

        self.con.execute(
            "UPDATE usuarios SET rol = ? WHERE id = ?", ("cliente", admin.id)
        )
        self.con.commit()
        with self.assertRaises(PermissionError):
            servicios.listar_destinos(self.con, admin)

    def test_crear_paquete_valida_fechas_y_guarda_relaciones_atomicamente(self) -> None:
        admin = servicios.crear_administrador_inicial(
            self.con, "Admin", "admin@example.com", _generar_password()
        )
        destino_uno = servicios.crear_destino(
            self.con, admin, Destino("Valle", "Chile", 100.0)
        )
        destino_dos = servicios.crear_destino(
            self.con, admin, Destino("Costa", "Chile", 80.0)
        )
        destino_tres = servicios.crear_destino(
            self.con, admin, Destino("Lago", "Chile", 50.0)
        )
        paquete = Paquete(
            "Ruta",
            date(2027, 1, 1),
            date(2027, 1, 5),
            4,
        )

        self.con.execute(
            """
            CREATE TRIGGER rechazar_ultimo_destino
            BEFORE INSERT ON paquete_destino
            WHEN NEW.destino_id = (SELECT MAX(id) FROM destinos)
            BEGIN
                SELECT RAISE(ABORT, 'fallo de prueba');
            END
            """
        )
        with self.assertRaises(sqlite3.IntegrityError):
            servicios.crear_paquete(
                self.con,
                admin,
                paquete,
                [destino_uno.id, destino_dos.id, destino_tres.id],
            )
        self.assertEqual(
            self.con.execute("SELECT COUNT(*) FROM paquetes").fetchone()[0], 0
        )
        self.assertEqual(
            self.con.execute("SELECT COUNT(*) FROM paquete_destino").fetchone()[0],
            0,
        )
        self.con.execute("DROP TRIGGER rechazar_ultimo_destino")

        creado = servicios.crear_paquete(
            self.con,
            admin,
            paquete,
            [destino_uno.id, destino_dos.id, destino_tres.id],
        )
        self.assertEqual(creado.calcular_costo(), 230.0)
        self.assertEqual(len(creado.destinos), 3)
        self.assertEqual(
            servicios.listar_paquetes(
                self.con,
                servicios.registrar_usuario(
                    self.con, "Cliente", "cliente@example.com", _generar_password()
                ),
            )[0].calcular_costo(),
            230.0,
        )
        self.assertEqual(fecha_valida("2027-01-01"), date(2027, 1, 1))
        self.assertIsNone(fecha_valida("20261301"))
        self.assertIsNone(fecha_valida("20270101"))

        with self.assertRaisesRegex(ValueError, "posterior"):
            servicios.crear_paquete(
                self.con,
                admin,
                Paquete(
                    "Fechas inválidas",
                    date(2027, 1, 5),
                    date(2027, 1, 1),
                    1,
                ),
                [destino_uno.id],
            )
        self.assertEqual(
            self.con.execute("SELECT COUNT(*) FROM paquetes").fetchone()[0], 1
        )

    def test_datos_persisten_al_reabrir_base(self) -> None:
        with tempfile.TemporaryDirectory() as directorio:
            ruta = str(Path(directorio) / "viajes.db")
            con = conectar(ruta)
            inicializar(con)
            admin = servicios.crear_administrador_inicial(
                con, "Admin", "admin@example.com", _generar_password()
            )
            cliente = servicios.registrar_usuario(
                con, "Cliente", "cliente@example.com", _generar_password()
            )
            destino = servicios.crear_destino(
                con, admin, Destino("Valle", "Chile", 75.0)
            )
            paquete = servicios.crear_paquete(
                con,
                admin,
                Paquete("Ruta", date(2027, 1, 1), date(2027, 1, 3), 2),
                [destino.id],
            )
            servicios.reservar(con, cliente.id, paquete.id, 1)
            con.close()

            con = conectar(ruta)
            inicializar(con)
            try:
                self.assertEqual(len(servicios.listar_destinos(con, admin)), 1)
                self.assertEqual(len(servicios.listar_paquetes(con, cliente)), 1)
                self.assertEqual(
                    len(servicios.historial_reservas(con, cliente.id)), 1
                )
                self.assertEqual(
                    con.execute(
                        "SELECT cupos FROM paquetes WHERE id = ?", (paquete.id,)
                    ).fetchone()[0],
                    1,
                )
            finally:
                con.close()

    def test_reserva_descuenta_cupos_y_cancelacion_devuelve_cupos(self) -> None:
        admin = servicios.crear_administrador_inicial(
            self.con, "Admin", "admin@example.com", _generar_password()
        )
        cliente = servicios.registrar_usuario(
            self.con, "Cliente", "cliente@example.com", _generar_password()
        )
        otro_cliente = servicios.registrar_usuario(
            self.con, "Otro", "otro@example.com", _generar_password()
        )
        destino = servicios.crear_destino(
            self.con, admin, Destino("Valle", "Chile", 125.0)
        )
        paquete = servicios.crear_paquete(
            self.con,
            admin,
            Paquete("Ruta", date(2027, 1, 1), date(2027, 1, 5), 3),
            [destino.id],
        )

        total = servicios.reservar(self.con, cliente.id, paquete.id, 2)
        self.assertEqual(total, 250.0)
        self.assertEqual(
            self.con.execute(
                "SELECT cupos FROM paquetes WHERE id = ?", (paquete.id,)
            ).fetchone()[0],
            1,
        )
        with self.assertRaisesRegex(ValueError, "No hay cupos"):
            servicios.reservar(self.con, cliente.id, paquete.id, 2)
        self.assertEqual(
            self.con.execute(
                "SELECT cupos FROM paquetes WHERE id = ?", (paquete.id,)
            ).fetchone()[0],
            1,
        )
        historial = servicios.historial_reservas(self.con, cliente.id)
        self.assertEqual(len(historial), 1)
        self.assertEqual(historial[0].total, 250.0)

        with self.assertRaises(PermissionError):
            servicios.cancelar_reserva(self.con, otro_cliente.id, historial[0].id)
        servicios.cancelar_reserva(self.con, cliente.id, historial[0].id)
        historial_actualizado = servicios.historial_reservas(
            self.con, cliente.id
        )
        self.assertEqual(historial_actualizado[0].estado, "cancelada")
        self.assertEqual(
            self.con.execute(
                "SELECT cupos FROM paquetes WHERE id = ?", (paquete.id,)
            ).fetchone()[0],
            3,
        )
        with self.assertRaisesRegex(ValueError, "ya está cancelada"):
            servicios.cancelar_reserva(self.con, cliente.id, historial[0].id)


if __name__ == "__main__":
    unittest.main()
