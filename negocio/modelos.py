"""Modelos de dominio de Viajes Aventura."""

from dataclasses import dataclass, field
from datetime import date


@dataclass
class Usuario:
    nombre: str
    email: str
    password_hash: bytes
    rol: str = "cliente"
    id: int | None = None


@dataclass
class Destino:
    nombre: str
    pais: str
    costo_base: float
    descripcion: str | None = None
    id: int | None = None


@dataclass
class Paquete:
    nombre: str
    fecha_inicio: date
    fecha_fin: date
    cupos: int
    destinos: list[Destino] = field(default_factory=list)
    id: int | None = None

    def calcular_costo(self) -> float:
        return sum((destino.costo_base for destino in self.destinos), 0.0)

    def hay_disponibilidad(self, cantidad: int) -> bool:
        return 0 < cantidad <= self.cupos


@dataclass
class Reserva:
    fecha_reserva: date
    cantidad_personas: int
    total: float
    estado: str = "confirmada"
    id: int | None = None
    usuario_id: int | None = None
    paquete_id: int | None = None

    def confirmar(self) -> None:
        self.estado = "confirmada"

    def cancelar(self) -> None:
        self.estado = "cancelada"
