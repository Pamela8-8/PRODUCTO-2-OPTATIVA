# Gestor de Tareas con JWT (FastAPI + SQLAlchemy + Neon)

## Cómo conectarlo a tu base de datos
1. Abre el archivo `.env` (ya trae tu `DATABASE_URL` de Neon). Si necesitas cambiarla, es la única línea que debes tocar.
2. Cambia `JWT_SECRET` por tu propia cadena larga (ya viene una aleatoria) y, si quieres, `ADMIN_EMAIL` / `ADMIN_PASSWORD`.

## Ejecutar
```bash
py -m pip install -r requirements.txt
py run.py
```
Abre http://127.0.0.1:8001  (la documentación de la API está en /docs; botón **Authorize** → pega el token).

Al arrancar, el programa **solo**: crea la tabla `usuarios_tareas`, agrega la columna `usuario_id` a tu tabla `tareas` existente y crea el administrador inicial. Las tareas que ya tenías pasan a ser del administrador.

## Acceso inicial
- Administrador: `admin@tareas.com` / `Admin123!`  → **cámbialo en `.env` antes de entregar/publicar** (solo se aplica la primera vez que se crea).
- Cualquier persona puede crear su cuenta desde "Crear cuenta" (rol usuario).

## Roles
| | usuario | admin |
|---|---|---|
| Ver/crear/editar/borrar **sus** tareas | ✅ | ✅ |
| Ver y editar tareas **de todos** | ❌ | ✅ |
| Pestaña Usuarios (cambiar rol / eliminar cuentas) | ❌ | ✅ |

## Endpoints
`POST /auth/register` · `POST /auth/login` · `GET /auth/me` · `GET/POST /tareas/` · `GET /tareas/resumen` · `GET/PUT/DELETE /tareas/{id}` · `GET /usuarios` · `PATCH /usuarios/{id}/rol` · `DELETE /usuarios/{id}`

## Cómo abrirlo (Windows)
Doble clic en `iniciar.bat` (instala lo necesario y deja el servidor corriendo; **no cierres la ventana**).
Luego abre **http://127.0.0.1:8001** (también sirve http://localhost:8001).
