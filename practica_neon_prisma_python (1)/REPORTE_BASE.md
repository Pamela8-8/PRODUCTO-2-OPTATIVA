# Reporte de práctica: Base de datos en Neon con Prisma y Python

**Nombre:** ____________________________________  
**Materia:** ___________________________________  
**Grupo:** _____________________________________  
**Fecha:** _____________________________________  

## 1. Objetivo
Crear una base de datos relacional PostgreSQL en Neon, modelarla con Prisma, crear vistas SQL y consultarla desde una aplicación desarrollada en Python.

## 2. Introducción
La práctica consiste en desarrollar una solución básica para administrar estudiantes, cursos, inscripciones y calificaciones. Neon aloja la base de datos PostgreSQL en la nube; Prisma permite definir las tablas y relaciones mediante un esquema; y Python permite insertar y consultar información.

## 3. Procedimiento
1. Se preparó el entorno instalando Python, Node.js y Visual Studio Code.
2. Se creó una carpeta para organizar los archivos del proyecto y un entorno virtual de Python.
3. Se creó el proyecto `escuela_practica` en Neon y se configuraron las cadenas de conexión en el archivo `.env`.
4. Se definieron los modelos Estudiante, Curso, Inscripcion y Calificacion en `prisma/schema.prisma`.
5. Se ejecutó la migración de Prisma para crear las tablas en PostgreSQL.
6. Se crearon las vistas SQL para consultar promedios, cursos inscritos y boletas. También se agregó la vista de reprobados.
7. Se insertaron datos de prueba en cursos, estudiantes, inscripciones y calificaciones.
8. Se desarrolló y ejecutó `app.py` para registrar y consultar información desde Python.

**Agregar aquí las capturas reales de cada actividad.**

## 4. Cuestionario

**1. ¿Qué ventaja tiene usar Neon frente a instalar PostgreSQL localmente?**  
Permite utilizar una base de datos PostgreSQL en la nube sin instalar ni administrar un servidor local.

**2. ¿Para qué sirve DATABASE_URL y para qué DIRECT_URL?**  
DATABASE_URL contiene la conexión utilizada por la aplicación Python (conexión pooled). DIRECT_URL contiene la conexión directa utilizada por Prisma para migraciones y operaciones de esquema.

**3. ¿Qué relación existe entre estudiantes, inscripciones y cursos?**  
La tabla Inscripcion relaciona a un estudiante con un curso. Un estudiante puede tener varias inscripciones y un curso puede tener varios estudiantes inscritos.

**4. ¿Por qué la tabla calificaciones se relaciona con inscripciones y no directamente con estudiantes?**  
Porque la calificación corresponde a una inscripción específica; así se identifica el curso al que pertenece la evaluación del estudiante.

**5. ¿Qué diferencia hay entre una tabla y una vista?**  
Una tabla almacena registros. Una vista guarda una consulta SQL que presenta datos de una o varias tablas.

**6. ¿Por qué es importante no publicar el archivo .env?**  
Porque contiene credenciales y cadenas de conexión que podrían permitir el acceso no autorizado a la base de datos.

**7. ¿Qué consulta ejecutarías para obtener el promedio de un solo estudiante?**
```sql
SELECT *
FROM vista_promedio_estudiante
WHERE estudiante_id = 1;
```

## 5. Conclusión
Con esta práctica se integraron una base de datos PostgreSQL en la nube, el modelado de tablas y relaciones con Prisma, las vistas SQL y una aplicación en Python. Se comprobó cómo estos componentes trabajan juntos para almacenar, organizar y consultar información escolar.

## 6. Evidencias
- Evidencia 1: entorno virtual y dependencias.
- Evidencia 2: proyecto creado en Neon.
- Evidencia 3: tablas creadas.
- Evidencia 4: vistas SQL ejecutadas.
- Evidencia 5: datos de prueba insertados.
- Evidencia 6: menú Python y consulta con resultados.
