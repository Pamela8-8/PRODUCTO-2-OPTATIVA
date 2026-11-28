# Práctica: Neon + Prisma + Python

## Requisitos
- Python 3.10 o superior
- Node.js 18 o superior
- Visual Studio Code
- Cuenta gratuita de Neon

## 1. Crear el proyecto en Neon
1. Entra a https://neon.tech/ y crea una cuenta.
2. Crea un proyecto llamado `escuela_practica`.
3. Abre **Connect** y copia las dos cadenas PostgreSQL:
   - Pooled (host con `-pooler`) para `DATABASE_URL`.
   - Directa (sin `-pooler`) para `DIRECT_URL`.
4. En la carpeta del proyecto, copia `.env.example` y renombra la copia a `.env`.
5. Pega las URLs reales. No compartas el archivo `.env`.

## 2. Abrir el proyecto
Abre esta carpeta en VS Code. Abre Terminal > New Terminal.

En Windows PowerShell:
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
npm install
```
Si PowerShell bloquea la activación, usa CMD y ejecuta:
```cmd
.venv\Scripts\activate.bat
```

## 3. Crear tablas con Prisma
Asegúrate de que `.env` esté en la carpeta raíz y ejecuta:
```bash
npx prisma migrate dev --name inicial
```
Esto crea las cuatro tablas: estudiantes, cursos, inscripciones y calificaciones.

## 4. Crear las vistas SQL
Abre Neon > proyecto > SQL Editor. Copia y ejecuta todo el contenido de `sql/vistas.sql`.
Se crean cuatro vistas: promedio, cursos inscritos, boleta y reprobados.

## 5. Insertar datos de prueba
En Neon > SQL Editor ejecuta el contenido de `sql/datos_prueba.sql` UNA SOLA VEZ.
El script usa IDs iniciales 1, 2 y 3, por eso está pensado para una base nueva y vacía.

## 6. Ejecutar la aplicación
En la terminal de VS Code:
```bash
python app.py
```
Prueba las opciones 4, 5, 6 y 7. También puedes registrar un estudiante desde la opción 1.

## 7. Evidencias que debes tomar tú
1. Terminal con entorno virtual y dependencias instaladas.
2. Proyecto `escuela_practica` visible en Neon (oculta datos privados).
3. Tablas creadas en Neon.
4. Ejecución de `SELECT * FROM vista_promedio_estudiante;` en Neon.
5. Datos de prueba insertados.
6. Menú de Python y al menos una consulta con resultados.

## Problemas frecuentes
- `DATABASE_URL` no encontrada: revisa que el archivo se llame exactamente `.env` y esté junto a `app.py`.
- Error de contraseña/conexión: vuelve a copiar las cadenas desde Neon y revisa que no tengan espacios.
- `prisma` no reconocido: ejecuta `npm install` en la carpeta raíz y después `npx prisma migrate dev --name inicial`.
- No aparecen resultados: primero inserta los datos de prueba y vuelve a consultar.
- Error de tabla inexistente: ejecuta primero la migración de Prisma y después `sql/vistas.sql`.

## Seguridad
No publiques ni envíes tu archivo `.env` con credenciales reales. Comparte solamente `.env.example` sin contraseñas.

---

# Parte 2: Servidor web con Prisma ORM + JWT (roles ADMINISTRADOR y ESTUDIANTE)

Lo anterior (menú de Python, vistas SQL) sigue funcionando igual. Esta parte agrega un servidor **Express + Prisma Client** con login y una interfaz web.

## Conectar a tu base de datos
1. Copia `.env.example` a `.env` (si ya lo tienes, solo agrega las variables nuevas).
2. Pega `DATABASE_URL` (pooled) y `DIRECT_URL` (directa) de Neon, igual que en la Parte 1.
3. Cambia `JWT_SECRET` por una cadena larga y aleatoria, y define `ADMIN_EMAIL` / `ADMIN_PASSWORD`.

## Poner en marcha
1. En Neon > SQL Editor ejecuta `sql/crear_tablas.sql`, luego `sql/vistas.sql` y `sql/datos_prueba.sql` (en una base solo para estudiantes).
2. Terminal dentro de la carpeta:
```bash
npm install
npm start
```
Abre http://localhost:3000

> Evita `npx prisma db push` si la base la comparten otros proyectos: Prisma puede borrar las tablas que no estan en su esquema.

## Acceso inicial
- Administrador: el de `ADMIN_EMAIL` / `ADMIN_PASSWORD` (por defecto `admin@escuela.mx` / `Admin123!`). Se crea solo la primera vez que arranca el servidor.
- Estudiantes de prueba: `ana@escuela.mx` y `luis@escuela.mx` con `Estudiante123!` (se crean solos si cargaste `datos_prueba.sql`). En la pantalla de login elige el rol Administrador o Estudiante.
- Otros estudiantes: el administrador entra a **Estudiantes → Dar acceso** (o escribe una contraseña al registrar al estudiante). El estudiante inicia sesión con **su correo** y esa contraseña.

## Roles
| Acción | ADMINISTRADOR | ESTUDIANTE |
|---|---|---|
| CRUD de estudiantes, cursos, inscripciones, calificaciones | ✅ | ❌ |
| Resumen y reportes (promedios, reprobados, cursos inscritos) | ✅ | ❌ |
| Dar / quitar acceso, crear administradores, desactivar cuentas | ✅ | ❌ |
| Ver **su propia** boleta y promedio | ✅ (de cualquiera) | ✅ (solo la suya) |
| Cambiar su contraseña | ✅ | ✅ |

El servidor valida el rol en cada petición; un estudiante nunca puede pedir la boleta de otro (la ruta `/api/mi/boleta` usa el estudiante ligado a su token).

## Problemas frecuentes (Parte 2)
- `Falta JWT_SECRET`: agrégalo al `.env` (mínimo 16 caracteres).
- `No se pudo iniciar...`: revisa `.env` y que hayas ejecutado `sql/crear_tablas.sql` en Neon.
- `Cannot find module '.prisma/client'`: ejecuta `npx prisma generate`.

## Cómo abrirlo (Windows)
Con tu `.env` ya listo, doble clic en `iniciar.bat` (instala, crea las tablas y deja el servidor corriendo; **no cierres la ventana**).
Luego abre **http://localhost:3000**.
