-- TABLAS DEL CONTROL DE ESTUDIANTES (Neon > SQL Editor > pegar todo > Run)
-- Equivale a prisma/schema.prisma, pero sin usar "prisma db push" (que puede borrar tablas ajenas).
-- Es seguro ejecutarlo varias veces: solo crea lo que falte y no borra nada.
-- Usalo en la base de ESTUDIANTES (no en la de Tareas ni la de Inventario).

DO $$ BEGIN
    CREATE TYPE "Rol" AS ENUM ('ADMINISTRADOR', 'ESTUDIANTE');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

CREATE TABLE IF NOT EXISTS estudiantes (
    id        SERIAL PRIMARY KEY,
    nombre    TEXT NOT NULL,
    email     TEXT NOT NULL UNIQUE,
    fecha_nac TIMESTAMP(3)
);

CREATE TABLE IF NOT EXISTS cursos (
    id       SERIAL PRIMARY KEY,
    nombre   TEXT NOT NULL UNIQUE,
    creditos INTEGER NOT NULL DEFAULT 3
);

CREATE TABLE IF NOT EXISTS inscripciones (
    id            SERIAL PRIMARY KEY,
    estudiante_id INTEGER NOT NULL REFERENCES estudiantes(id) ON DELETE CASCADE,
    curso_id      INTEGER NOT NULL REFERENCES cursos(id) ON DELETE CASCADE,
    fecha         TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (estudiante_id, curso_id)
);

CREATE TABLE IF NOT EXISTS calificaciones (
    id             SERIAL PRIMARY KEY,
    inscripcion_id INTEGER NOT NULL REFERENCES inscripciones(id) ON DELETE CASCADE,
    parcial        INTEGER NOT NULL,
    calificacion   DECIMAL(5,2) NOT NULL
);

CREATE TABLE IF NOT EXISTS usuarios (
    id            SERIAL PRIMARY KEY,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    rol           "Rol" NOT NULL DEFAULT 'ESTUDIANTE',
    activo        BOOLEAN NOT NULL DEFAULT TRUE,
    creado        TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    estudiante_id INTEGER UNIQUE REFERENCES estudiantes(id) ON DELETE CASCADE
);
