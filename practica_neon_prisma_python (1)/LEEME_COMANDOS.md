# Control de Estudiantes (Prisma + JWT) — pasos

## A) Base de datos (una sola vez, en Neon > SQL Editor)
Usa una base de Neon **exclusiva para estudiantes**. Pega y ejecuta, en este orden:
1. `sql/crear_tablas.sql`  (crea estudiantes, cursos, inscripciones, calificaciones y usuarios)
2. `sql/vistas.sql`        (las 4 vistas, para el menu de Python)
3. `sql/datos_prueba.sql`  (2 estudiantes, 3 cursos y calificaciones de ejemplo)

> No uses `npx prisma db push` en una base compartida con otros proyectos: puede borrar sus tablas.

## B) Conectar el codigo
Abre `.env` y pega tu cadena de Neon en `DATABASE_URL` y `DIRECT_URL` (puede ser la misma).

## C) Ejecutar (terminal dentro de esta carpeta)
```powershell
npm install
npm start
```
Deja la terminal abierta y abre **http://localhost:3000**

## D) Entrar (en la pantalla de login elige el rol)
| Rol | Correo | Contrasena |
|---|---|---|
| Administrador | `admin@escuela.mx` | `Admin123!` |
| Estudiante | `ana@escuela.mx` | `Estudiante123!` |
| Estudiante | `luis@escuela.mx` | `Estudiante123!` |

Los accesos de Ana y Luis se crean solos al arrancar si ya cargaste `datos_prueba.sql`
(si lo cargaste despues, reinicia el servidor). Para otros estudiantes: Administrador → Estudiantes → **Dar acceso**.

Requiere Node.js 18+ (`node --version`). El menu de terminal `py app.py` sigue funcionando igual.
