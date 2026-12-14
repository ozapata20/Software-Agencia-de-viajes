# Viajes Aventura

Sistema de consola en Python para administrar destinos y paquetes turísticos,
registrar usuarios y gestionar reservas con SQLite.

## Requisitos

- Python 3.10 o superior.
- SQLite, incluido en la biblioteca estándar de Python.
- Dependencia: bcrypt (versión fijada en `requirements.txt`).

## Instalación y ejecución

Desde la raíz del repositorio:

```powershell
python -m pip install -r requirements.txt
python main.py
```

La base de datos `viajes.db` y sus tablas se crean al iniciar la aplicación.
Los registros se conservan entre ejecuciones.

Para crear el primer administrador, define `VIAJES_ADMIN_PASSWORD` en el
entorno de la sesión y ejecuta:

```powershell
python -m scripts.crear_admin
```

El programa solicita el nombre y el correo del administrador. No guardes el
valor de la variable de entorno en archivos versionados. Los clientes pueden
registrarse desde el menú principal.

## Funcionalidades

| Área | Funcionalidades |
| --- | --- |
| Usuarios | Registro, inicio de sesión con bcrypt y bloqueo temporal tras cinco intentos fallidos |
| Destinos | Crear, listar, modificar y eliminar como administrador |
| Paquetes | Crear paquetes con uno o más destinos; consultar costo calculado y cupos |
| Reservas | Reservar, consultar historial y cancelar reservas propias |

Las reservas y los cambios de cupos se guardan en una única transacción. Los
destinos asociados a paquetes no se pueden eliminar.

## Estructura

```text
auxiliares/       Validaciones
datos/            Conexión SQLite y repositorios
negocio/          Modelos y servicios
presentacion/     Menús de consola
scripts/          Inicialización del primer administrador
tests/            Pruebas automatizadas
docs/             Registro de uso de IA
main.py           Punto de entrada
requirements.txt  Dependencias fijadas
```

## Pruebas

```powershell
python -m unittest discover -s tests -v
```

No se incluyen cuentas ni contraseñas de prueba. Crea un administrador con el
procedimiento anterior; después, registra usuarios cliente desde la aplicación.