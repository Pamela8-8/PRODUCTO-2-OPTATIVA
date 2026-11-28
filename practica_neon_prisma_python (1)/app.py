import os
from decimal import Decimal, InvalidOperation

import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

VISTAS_PERMITIDAS = {
    "vista_promedio_estudiante",
    "vista_cursos_inscritos",
    "vista_boleta_estudiante",
    "vista_reprobados",
}


def conectar():
    if not DATABASE_URL:
        raise RuntimeError(
            "No se encontró DATABASE_URL. Crea el archivo .env "
            "a partir de .env.example y agrega tu conexión de Neon."
        )
    return psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)


def insertar_estudiante(nombre, email, fecha_nac=None):
    with conectar() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO estudiantes (nombre, email, fecha_nac)
                VALUES (%s, %s, %s)
                RETURNING id, nombre, email;
                """,
                (nombre, email, fecha_nac),
            )
            return cur.fetchone()


def inscribir(estudiante_id, curso_id):
    with conectar() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO inscripciones (estudiante_id, curso_id)
                VALUES (%s, %s)
                ON CONFLICT (estudiante_id, curso_id) DO NOTHING
                RETURNING id;
                """,
                (estudiante_id, curso_id),
            )
            resultado = cur.fetchone()
            if resultado is None:
                cur.execute(
                    """
                    SELECT id FROM inscripciones
                    WHERE estudiante_id = %s AND curso_id = %s;
                    """,
                    (estudiante_id, curso_id),
                )
                resultado = cur.fetchone()
            return resultado


def registrar_calificacion(inscripcion_id, parcial, calificacion):
    with conectar() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO calificaciones (inscripcion_id, parcial, calificacion)
                VALUES (%s, %s, %s)
                RETURNING id, parcial, calificacion;
                """,
                (inscripcion_id, parcial, calificacion),
            )
            return cur.fetchone()


def consultar_vista(nombre_vista):
    if nombre_vista not in VISTAS_PERMITIDAS:
        raise ValueError("Vista no permitida")
    with conectar() as conn:
        with conn.cursor() as cur:
            # El nombre se valida contra una lista cerrada de vistas permitidas.
            cur.execute(f"SELECT * FROM {nombre_vista};")
            return cur.fetchall()


def mostrar_filas(filas):
    if not filas:
        print("No hay registros para mostrar.")
        return
    for fila in filas:
        print(dict(fila))


def menu():
    while True:
        print("\n=== ESCUELA ITP CONECTA ===")
        print("1. Registrar estudiante")
        print("2. Inscribir estudiante")
        print("3. Registrar calificación")
        print("4. Promedio por estudiante")
        print("5. Cursos e inscritos")
        print("6. Boleta detallada")
        print("7. Estudiantes reprobados")
        print("8. Salir")

        opcion = input("Opción: ").strip()

        try:
            if opcion == "1":
                nombre = input("Nombre: ").strip()
                email = input("Email: ").strip()
                fecha = input("Fecha nacimiento YYYY-MM-DD (opcional): ").strip() or None
                print("Estudiante registrado:", dict(insertar_estudiante(nombre, email, fecha)))

            elif opcion == "2":
                estudiante_id = int(input("ID estudiante: "))
                curso_id = int(input("ID curso: "))
                print("Inscripción:", dict(inscribir(estudiante_id, curso_id)))

            elif opcion == "3":
                inscripcion_id = int(input("ID inscripción: "))
                parcial = int(input("Parcial: "))
                calificacion = Decimal(input("Calificación (0 a 10): "))
                if not Decimal("0") <= calificacion <= Decimal("10"):
                    raise ValueError("La calificación debe estar entre 0 y 10.")
                print("Calificación registrada:",
                      dict(registrar_calificacion(inscripcion_id, parcial, calificacion)))

            elif opcion == "4":
                mostrar_filas(consultar_vista("vista_promedio_estudiante"))

            elif opcion == "5":
                mostrar_filas(consultar_vista("vista_cursos_inscritos"))

            elif opcion == "6":
                mostrar_filas(consultar_vista("vista_boleta_estudiante"))

            elif opcion == "7":
                mostrar_filas(consultar_vista("vista_reprobados"))

            elif opcion == "8":
                print("Práctica finalizada.")
                break

            else:
                print("Opción no válida. Elige del 1 al 8.")

        except (ValueError, InvalidOperation) as error:
            print("Dato incorrecto:", error)
        except psycopg2.Error as error:
            print("Error de PostgreSQL:", error)
        except Exception as error:
            print("Error:", error)


if __name__ == "__main__":
    menu()
