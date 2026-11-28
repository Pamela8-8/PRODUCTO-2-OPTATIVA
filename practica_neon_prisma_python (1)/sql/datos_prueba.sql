-- Ejecutar una sola vez en una base nueva y vacía.
INSERT INTO cursos (nombre, creditos) VALUES
('Bases de Datos', 5),
('Programación Python', 6),
('Matemáticas Discretas', 4);

INSERT INTO estudiantes (nombre, email, fecha_nac) VALUES
('Ana López', 'ana@escuela.mx', '2005-03-12'),
('Luis Pérez', 'luis@escuela.mx', '2004-11-25');

INSERT INTO inscripciones (estudiante_id, curso_id) VALUES
(1, 1),
(1, 2),
(2, 1);

INSERT INTO calificaciones (inscripcion_id, parcial, calificacion) VALUES
(1, 1, 9.5),
(1, 2, 8.8),
(2, 1, 7.9),
(3, 1, 10.0);
