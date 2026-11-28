# Control de Inventario con JWT y roles (FastAPI + psycopg2 + Neon)

## Cómo conectarlo a tu base de datos
1. Abre `.env` (ya trae tu `DATABASE_URL` de Neon).
2. Cambia `JWT_SECRET` por tu propia cadena larga y, si quieres, `ADMIN_EMAIL` / `ADMIN_PASSWORD`.

## Ejecutar
```bash
cd "Inventario APP/app"
py -m pip install -r requirements.txt
py run.py
```
Abre http://127.0.0.1:8002  (API en /docs).

Al arrancar crea **solo**: la tabla `usuarios_inventario`, la columna `id_usuario` en `historial_inventario` (para saber quién hizo cada movimiento) y el administrador inicial. Tus tablas `categorias`, `proveedores`, `productos` e `historial_inventario` deben existir ya (como las tenías).

## Acceso inicial
- `admin@inventario.com` / `Admin123!` (rol administrador) → cámbialo en `.env` antes de entregar. Desde la pestaña **Usuarios** creas a los almacenistas.

**Importante:** en cada arranque el administrador se sincroniza con `ADMIN_EMAIL` / `ADMIN_PASSWORD` del `.env` (restablece la contraseña, lo activa y le da rol administrador). Para cambiar su contraseña, edita `.env` y reinicia el servidor.

## Roles
| Acción | administrador | almacenista |
|---|---|---|
| Ver inventario, categorías, proveedores, alertas, historial | ✅ | ✅ |
| Movimientos ENTRADA / SALIDA | ✅ | ✅ |
| Movimiento AJUSTE | ✅ | ❌ |
| Crear / editar / borrar productos, categorías, proveedores | ✅ | ❌ |
| Gestionar usuarios (crear, cambiar rol, desactivar, eliminar) | ✅ | ❌ |

Los permisos se validan en el **servidor** (el frontend solo oculta botones): un almacenista que intente llamar la API directamente recibe 403.

Nota: se eliminó la copia duplicada del frontend (`Inventario APP/static`); ahora solo existe `app/static/index.html`, que es la que sirve `main.py`.

## Cómo abrirlo (Windows)
Doble clic en `iniciar.bat` (instala lo necesario y deja el servidor corriendo; **no cierres la ventana**).
Luego abre **http://127.0.0.1:8002** (también sirve http://localhost:8002).

## Cuentas de prueba (pantalla de login: elige "Administrador" o "Almacenista")
- Administrador: `admin@inventario.com` / `Admin123!`
- Almacenista:   `almacen@inventario.com` / `Almacen123!`
Si eliges un rol que no corresponde a la cuenta, el sistema no te deja entrar.
