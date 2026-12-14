"""Pruebas de entrada y salida de los menús."""

import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from datos.conexion import conectar, inicializar
from presentacion.menus import menu_principal


class MenusTests(unittest.TestCase):
    def setUp(self) -> None:
        self.con = conectar(":memory:")
        inicializar(self.con)

    def tearDown(self) -> None:
        self.con.close()

    def test_menu_rechaza_opciones_invalidas_y_permite_salir(self) -> None:
        salida = io.StringIO()
        with patch("builtins.input", side_effect=["abc", "9", "0"]):
            with redirect_stdout(salida):
                menu_principal(self.con)

        self.assertIn("Ingrese un número entero", salida.getvalue())
        self.assertIn("Hasta pronto.", salida.getvalue())

    def test_menu_finaliza_sin_error_si_se_cierra_entrada(self) -> None:
        salida = io.StringIO()
        with patch("builtins.input", side_effect=EOFError):
            with redirect_stdout(salida):
                menu_principal(self.con)

        self.assertIn("Entrada finalizada", salida.getvalue())


if __name__ == "__main__":
    unittest.main()
