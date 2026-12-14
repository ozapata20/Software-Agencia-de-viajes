# Registro de uso de IA

| Fragmento solicitado | Sugerencia generada | Decisión y motivo |
| --- | --- | --- |
| Esqueleto inicial ejecutable para ES4 | Estructura de paquetes, punto de entrada y menú temporal | Usado; mantiene el Paso 1 acotado y permite ejecutar el proyecto sin implementar funciones de pasos posteriores. |
| Conexión y esquema SQLite para ES4 | Funciones `conectar` e `inicializar` con las tablas requeridas | Usado; habilita claves foráneas, entrega filas como `sqlite3.Row` y crea el esquema idempotentemente. |
| Modelos de dominio ES4 | Dataclasses para usuarios, destinos, paquetes y reservas | Usado; el costo y la disponibilidad son comportamientos del paquete, y el estado de reserva se modifica con métodos de dominio. |
| Usuarios, autenticación y destinos ES4 | Validación de datos, bcrypt, bloqueo temporal, control de rol, repositorios y CRUD administrativo | Usado; el bloqueo dura cinco minutos, los accesos se validan en negocio y las consultas usan parámetros SQL. |
| Paquetes y reservas ES4 | Creación transaccional de paquetes, cálculo de costo, reserva, historial y cancelación | Usado; los cambios en reservas y cupos se confirman o revierten como una sola transacción. |
| Menús, pruebas y documentación ES4 | Flujos de consola por rol, pruebas de aceptación y guía de ejecución | Usado; valida entradas, maneja el fin de entrada sin traceback y documenta la creación segura del administrador. |
