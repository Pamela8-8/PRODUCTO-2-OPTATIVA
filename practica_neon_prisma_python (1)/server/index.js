require('dotenv').config();

const path = require('path');
const express = require('express');
const rateLimit = require('express-rate-limit');

if (!process.env.JWT_SECRET || process.env.JWT_SECRET.length < 16) {
  console.error('Falta JWT_SECRET (mínimo 16 caracteres) en el archivo .env');
  process.exit(1);
}

const prisma = require('./prisma');
const {
  httpError, hashPassword, verifyPassword, firmarToken, usuarioPublico, autenticar, requiereRol,
} = require('./auth');

const app = express();
app.use(express.json({ limit: '100kb' }));

const wrap = (fn) => (req, res, next) => Promise.resolve(fn(req, res, next)).catch(next);
const ADMIN = requiereRol('ADMINISTRADOR');
const ESTUDIANTE = requiereRol('ESTUDIANTE');

// ===================== Validaciones =====================
const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

function texto(valor, campo, { min = 1, max = 120 } = {}) {
  const t = typeof valor === 'string' ? valor.trim() : '';
  if (t.length < min || t.length > max) throw httpError(400, `${campo}: debe tener entre ${min} y ${max} caracteres.`);
  return t;
}
function correo(valor) {
  const e = texto(valor, 'Correo', { min: 5, max: 120 }).toLowerCase();
  if (!EMAIL_RE.test(e)) throw httpError(400, 'Correo: formato inválido.');
  return e;
}
function password(valor, campo = 'Contraseña') {
  if (typeof valor !== 'string' || valor.length < 6 || Buffer.byteLength(valor) > 72) {
    throw httpError(400, `${campo}: debe tener al menos 6 caracteres (máximo 72).`);
  }
  return valor;
}
function entero(valor, campo, { min = 1, max = 2147483647 } = {}) {
  const n = Number(valor);
  if (!Number.isInteger(n) || n < min || n > max) throw httpError(400, `${campo}: número entero entre ${min} y ${max}.`);
  return n;
}
const idParam = (req) => entero(req.params.id, 'ID');

function fecha(valor) {
  if (valor === undefined || valor === null || valor === '') return null;
  const d = new Date(`${valor}T00:00:00.000Z`);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(valor) || Number.isNaN(d.getTime())) {
    throw httpError(400, 'Fecha de nacimiento: usa el formato AAAA-MM-DD.');
  }
  return d;
}
const fechaOut = (d) => (d ? d.toISOString().slice(0, 10) : null);

function calificacion(valor) {
  const n = Number(valor);
  if (valor === '' || valor === null || valor === undefined || !Number.isFinite(n) || n < 0 || n > 10) {
    throw httpError(400, 'Calificación: número entre 0 y 10.');
  }
  return Math.round(n * 100) / 100;
}

const promedio = (nums) => (nums.length ? Math.round((nums.reduce((a, b) => a + b, 0) / nums.length) * 100) / 100 : null);
const estadoDe = (prom) => (prom === null ? 'SIN CALIFICAR' : prom < 6 ? 'REPROBADO' : 'APROBADO'); // mismo criterio que vista_reprobados (< 6.0)

// ===================== AUTENTICACIÓN =====================
const limitadorLogin = rateLimit({
  windowMs: 15 * 60 * 1000,
  max: 30,
  standardHeaders: true,
  legacyHeaders: false,
  message: { detail: 'Demasiados intentos. Espera unos minutos e inténtalo de nuevo.' },
});

app.post('/api/auth/login', limitadorLogin, wrap(async (req, res) => {
  const email = correo(req.body.email);
  const clave = typeof req.body.password === 'string' ? req.body.password : '';
  const rolElegido = req.body.rol; // el rol con el que la persona dice querer entrar
  if (rolElegido !== undefined && !['ADMINISTRADOR', 'ESTUDIANTE'].includes(rolElegido)) throw httpError(400, 'Rol inválido.');
  const usuario = await prisma.usuario.findUnique({ where: { email }, include: { estudiante: true } });
  const ok = usuario && (await verifyPassword(clave, usuario.passwordHash));
  if (!ok) throw httpError(401, 'Correo o contraseña incorrectos.');
  if (!usuario.activo) throw httpError(403, 'Tu cuenta está desactivada. Contacta al administrador.');
  if (rolElegido && rolElegido !== usuario.rol) {
    throw httpError(403, `Esta cuenta no es de ${rolElegido === 'ADMINISTRADOR' ? 'administrador' : 'estudiante'}. Elige el rol correcto para tu cuenta.`);
  }
  res.json({ access_token: firmarToken(usuario), usuario: usuarioPublico(usuario) });
}));

app.get('/api/auth/me', autenticar, (req, res) => res.json(usuarioPublico(req.user)));

app.post('/api/auth/password', autenticar, wrap(async (req, res) => {
  const { actual, nueva } = req.body;
  if (!(await verifyPassword(typeof actual === 'string' ? actual : '', req.user.passwordHash))) {
    throw httpError(400, 'La contraseña actual no es correcta.');
  }
  await prisma.usuario.update({ where: { id: req.user.id }, data: { passwordHash: await hashPassword(password(nueva, 'Nueva contraseña')) } });
  res.json({ mensaje: 'Contraseña actualizada.' });
}));

// ===================== BOLETA (compartida) =====================
async function construirBoleta(estudianteId) {
  const est = await prisma.estudiante.findUnique({
    where: { id: estudianteId },
    include: {
      inscripciones: {
        orderBy: { id: 'asc' },
        include: { curso: true, calificaciones: { orderBy: { parcial: 'asc' } } },
      },
    },
  });
  if (!est) throw httpError(404, 'Estudiante no encontrado.');
  const todas = [];
  const cursos = est.inscripciones.map((i) => {
    const parciales = i.calificaciones.map((c) => ({ parcial: c.parcial, calificacion: Number(c.calificacion) }));
    parciales.forEach((p) => todas.push(p.calificacion));
    const prom = promedio(parciales.map((p) => p.calificacion));
    return { inscripcionId: i.id, curso: i.curso.nombre, creditos: i.curso.creditos, parciales, promedio: prom, estado: estadoDe(prom) };
  });
  const promGeneral = promedio(todas);
  return {
    estudiante: { id: est.id, nombre: est.nombre, email: est.email, fechaNac: fechaOut(est.fechaNac) },
    cursos,
    promedioGeneral: promGeneral,
    estado: estadoDe(promGeneral),
  };
}

// ===================== ESTUDIANTE (solo ve lo suyo) =====================
app.get('/api/mi/boleta', autenticar, ESTUDIANTE, wrap(async (req, res) => {
  if (!req.user.estudianteId) throw httpError(400, 'Tu cuenta no está ligada a un estudiante.');
  res.json(await construirBoleta(req.user.estudianteId));
}));

// ===================== ADMINISTRADOR =====================
// ---- Estudiantes ----
app.get('/api/estudiantes', autenticar, ADMIN, wrap(async (_req, res) => {
  const lista = await prisma.estudiante.findMany({
    orderBy: { id: 'asc' },
    include: { usuario: { select: { activo: true } }, inscripciones: { include: { calificaciones: true } } },
  });
  res.json(lista.map((e) => ({
    id: e.id,
    nombre: e.nombre,
    email: e.email,
    fechaNac: fechaOut(e.fechaNac),
    inscripciones: e.inscripciones.length,
    promedio: promedio(e.inscripciones.flatMap((i) => i.calificaciones.map((c) => Number(c.calificacion)))),
    tieneCuenta: !!e.usuario,
    cuentaActiva: e.usuario ? e.usuario.activo : false,
  })));
}));

app.post('/api/estudiantes', autenticar, ADMIN, wrap(async (req, res) => {
  const email = correo(req.body.email);
  const data = { nombre: texto(req.body.nombre, 'Nombre', { min: 2 }), email, fechaNac: fecha(req.body.fechaNac) };
  // Si el administrador escribe una contraseña, se crea también el acceso del estudiante
  if (req.body.password) {
    data.usuario = { create: { email, passwordHash: await hashPassword(password(req.body.password)), rol: 'ESTUDIANTE' } };
  }
  const e = await prisma.estudiante.create({ data });
  res.status(201).json({ id: e.id, nombre: e.nombre, email: e.email, cuentaCreada: !!data.usuario });
}));

app.put('/api/estudiantes/:id', autenticar, ADMIN, wrap(async (req, res) => {
  const id = idParam(req);
  const email = correo(req.body.email);
  const [e] = await prisma.$transaction([
    prisma.estudiante.update({ where: { id }, data: { nombre: texto(req.body.nombre, 'Nombre', { min: 2 }), email, fechaNac: fecha(req.body.fechaNac) } }),
    // el correo de acceso siempre sigue al correo del estudiante
    prisma.usuario.updateMany({ where: { estudianteId: id }, data: { email } }),
  ]);
  res.json({ id: e.id, nombre: e.nombre, email: e.email });
}));

app.delete('/api/estudiantes/:id', autenticar, ADMIN, wrap(async (req, res) => {
  await prisma.estudiante.delete({ where: { id: idParam(req) } }); // borra en cascada inscripciones, calificaciones y su cuenta
  res.status(204).end();
}));

app.post('/api/estudiantes/:id/cuenta', autenticar, ADMIN, wrap(async (req, res) => {
  const id = idParam(req);
  const est = await prisma.estudiante.findUnique({ where: { id } });
  if (!est) throw httpError(404, 'Estudiante no encontrado.');
  const passwordHash = await hashPassword(password(req.body.password));
  await prisma.usuario.upsert({
    where: { estudianteId: id },
    create: { email: est.email, passwordHash, rol: 'ESTUDIANTE', estudianteId: id },
    update: { passwordHash, activo: true },
  });
  res.json({ mensaje: 'Acceso del estudiante guardado.' });
}));

app.delete('/api/estudiantes/:id/cuenta', autenticar, ADMIN, wrap(async (req, res) => {
  await prisma.usuario.deleteMany({ where: { estudianteId: idParam(req) } });
  res.status(204).end();
}));

app.get('/api/estudiantes/:id/boleta', autenticar, ADMIN, wrap(async (req, res) => {
  res.json(await construirBoleta(idParam(req)));
}));

// ---- Cursos ----
const cursoOut = (c) => ({ id: c.id, nombre: c.nombre, creditos: c.creditos, inscritos: c._count ? c._count.inscripciones : 0 });

app.get('/api/cursos', autenticar, ADMIN, wrap(async (_req, res) => {
  const lista = await prisma.curso.findMany({ orderBy: { id: 'asc' }, include: { _count: { select: { inscripciones: true } } } });
  res.json(lista.map(cursoOut));
}));

app.post('/api/cursos', autenticar, ADMIN, wrap(async (req, res) => {
  const c = await prisma.curso.create({
    data: { nombre: texto(req.body.nombre, 'Nombre del curso', { min: 2 }), creditos: entero(req.body.creditos ?? 3, 'Créditos', { min: 1, max: 30 }) },
  });
  res.status(201).json(cursoOut(c));
}));

app.put('/api/cursos/:id', autenticar, ADMIN, wrap(async (req, res) => {
  const c = await prisma.curso.update({
    where: { id: idParam(req) },
    data: { nombre: texto(req.body.nombre, 'Nombre del curso', { min: 2 }), creditos: entero(req.body.creditos, 'Créditos', { min: 1, max: 30 }) },
  });
  res.json(cursoOut(c));
}));

app.delete('/api/cursos/:id', autenticar, ADMIN, wrap(async (req, res) => {
  await prisma.curso.delete({ where: { id: idParam(req) } });
  res.status(204).end();
}));

// ---- Inscripciones ----
app.get('/api/inscripciones', autenticar, ADMIN, wrap(async (_req, res) => {
  const lista = await prisma.inscripcion.findMany({
    orderBy: { id: 'desc' },
    include: { estudiante: true, curso: true, _count: { select: { calificaciones: true } } },
  });
  res.json(lista.map((i) => ({
    id: i.id, estudianteId: i.estudianteId, estudiante: i.estudiante.nombre,
    cursoId: i.cursoId, curso: i.curso.nombre, fecha: fechaOut(i.fecha), calificaciones: i._count.calificaciones,
  })));
}));

app.post('/api/inscripciones', autenticar, ADMIN, wrap(async (req, res) => {
  const i = await prisma.inscripcion.create({
    data: { estudianteId: entero(req.body.estudianteId, 'Estudiante'), cursoId: entero(req.body.cursoId, 'Curso') },
  });
  res.status(201).json({ id: i.id });
}));

app.delete('/api/inscripciones/:id', autenticar, ADMIN, wrap(async (req, res) => {
  await prisma.inscripcion.delete({ where: { id: idParam(req) } });
  res.status(204).end();
}));

// ---- Calificaciones ----
app.get('/api/calificaciones', autenticar, ADMIN, wrap(async (_req, res) => {
  const lista = await prisma.calificacion.findMany({
    orderBy: [{ inscripcionId: 'asc' }, { parcial: 'asc' }],
    include: { inscripcion: { include: { estudiante: true, curso: true } } },
  });
  res.json(lista.map((c) => ({
    id: c.id, inscripcionId: c.inscripcionId, estudiante: c.inscripcion.estudiante.nombre,
    curso: c.inscripcion.curso.nombre, parcial: c.parcial, calificacion: Number(c.calificacion),
  })));
}));

app.post('/api/calificaciones', autenticar, ADMIN, wrap(async (req, res) => {
  const c = await prisma.calificacion.create({
    data: {
      inscripcionId: entero(req.body.inscripcionId, 'Inscripción'),
      parcial: entero(req.body.parcial, 'Parcial', { min: 1, max: 10 }),
      calificacion: calificacion(req.body.calificacion),
    },
  });
  res.status(201).json({ id: c.id });
}));

app.put('/api/calificaciones/:id', autenticar, ADMIN, wrap(async (req, res) => {
  await prisma.calificacion.update({
    where: { id: idParam(req) },
    data: { parcial: entero(req.body.parcial, 'Parcial', { min: 1, max: 10 }), calificacion: calificacion(req.body.calificacion) },
  });
  res.json({ mensaje: 'Calificación actualizada.' });
}));

app.delete('/api/calificaciones/:id', autenticar, ADMIN, wrap(async (req, res) => {
  await prisma.calificacion.delete({ where: { id: idParam(req) } });
  res.status(204).end();
}));

// ---- Reportes (equivalen a las vistas SQL, calculados con Prisma) ----
app.get('/api/reportes', autenticar, ADMIN, wrap(async (_req, res) => {
  const [estudiantes, cursos, inscripciones] = await Promise.all([
    prisma.estudiante.count(),
    prisma.curso.findMany({ orderBy: { id: 'asc' }, include: { _count: { select: { inscripciones: true } } } }),
    prisma.inscripcion.findMany({ include: { estudiante: true, curso: true, calificaciones: true } }),
  ]);

  const porEstudiante = new Map();
  const reprobados = [];
  const todas = [];
  for (const i of inscripciones) {
    const notas = i.calificaciones.map((c) => Number(c.calificacion));
    todas.push(...notas);
    const acc = porEstudiante.get(i.estudianteId) || { nombre: i.estudiante.nombre, notas: [] };
    acc.notas.push(...notas);
    porEstudiante.set(i.estudianteId, acc);
    const prom = promedio(notas);
    if (prom !== null && prom < 6) reprobados.push({ estudiante: i.estudiante.nombre, curso: i.curso.nombre, promedio: prom });
  }

  res.json({
    totales: {
      estudiantes, cursos: cursos.length, inscripciones: inscripciones.length,
      calificaciones: todas.length, promedioGeneral: promedio(todas), reprobados: reprobados.length,
    },
    promedios: [...porEstudiante.values()]
      .map((e) => ({ estudiante: e.nombre, promedio: promedio(e.notas), evaluaciones: e.notas.length }))
      .filter((e) => e.promedio !== null)
      .sort((a, b) => b.promedio - a.promedio),
    cursos: cursos.map((c) => ({ curso: c.nombre, creditos: c.creditos, inscritos: c._count.inscripciones })),
    reprobados,
  });
}));

// ---- Usuarios del sistema ----
app.get('/api/usuarios', autenticar, ADMIN, wrap(async (_req, res) => {
  const lista = await prisma.usuario.findMany({ orderBy: { id: 'asc' }, include: { estudiante: true } });
  res.json(lista.map((u) => ({ id: u.id, email: u.email, rol: u.rol, activo: u.activo, nombre: usuarioPublico(u).nombre })));
}));

app.post('/api/usuarios', autenticar, ADMIN, wrap(async (req, res) => {
  // Aquí solo se crean administradores; los estudiantes reciben acceso desde su ficha.
  const u = await prisma.usuario.create({
    data: { email: correo(req.body.email), passwordHash: await hashPassword(password(req.body.password)), rol: 'ADMINISTRADOR' },
  });
  res.status(201).json({ id: u.id, email: u.email, rol: u.rol });
}));

app.patch('/api/usuarios/:id', autenticar, ADMIN, wrap(async (req, res) => {
  const id = idParam(req);
  if (id === req.user.id) throw httpError(400, 'No puedes desactivar tu propia cuenta.');
  if (typeof req.body.activo !== 'boolean') throw httpError(400, 'Indica activo: true o false.');
  const u = await prisma.usuario.update({ where: { id }, data: { activo: req.body.activo } });
  res.json({ id: u.id, activo: u.activo });
}));

app.delete('/api/usuarios/:id', autenticar, ADMIN, wrap(async (req, res) => {
  const id = idParam(req);
  if (id === req.user.id) throw httpError(400, 'No puedes eliminar tu propia cuenta.');
  await prisma.usuario.delete({ where: { id } });
  res.status(204).end();
}));

// ===================== Frontend y errores =====================
app.use('/api', (_req, _res, next) => next(httpError(404, 'Ruta no encontrada.')));
app.use(express.static(path.join(__dirname, '..', 'public')));

// eslint-disable-next-line no-unused-vars
app.use((err, _req, res, _next) => {
  if (err.status) return res.status(err.status).json({ detail: err.message });
  if (err.type === 'entity.parse.failed') return res.status(400).json({ detail: 'JSON inválido.' });
  if (err.code === 'P2002') return res.status(409).json({ detail: 'Ya existe un registro con ese valor único (correo, nombre de curso, inscripción repetida...).' });
  if (err.code === 'P2025') return res.status(404).json({ detail: 'El registro no existe.' });
  if (err.code === 'P2003') return res.status(409).json({ detail: 'Operación no permitida: hay datos relacionados o el elemento referenciado no existe.' });
  console.error(err);
  res.status(500).json({ detail: 'Error interno del servidor.' });
});

// ===================== Arranque =====================
async function asegurarAdmin() {
  const email = (process.env.ADMIN_EMAIL || 'admin@escuela.mx').trim().toLowerCase();
  const existe = await prisma.usuario.findUnique({ where: { email } });
  if (!existe) {
    await prisma.usuario.create({
      data: { email, passwordHash: await hashPassword(process.env.ADMIN_PASSWORD || 'Admin123!'), rol: 'ADMINISTRADOR' },
    });
    console.log(`Administrador inicial creado: ${email}`);
  }
}

// Cuentas de estudiante de prueba: solo si todavía no existe ningún acceso de estudiante
// y los estudiantes de ejemplo (sql/datos_prueba.sql) ya están en la base.
async function asegurarCuentasDemo() {
  if ((await prisma.usuario.count({ where: { rol: 'ESTUDIANTE' } })) > 0) return;
  const clave = process.env.ESTUDIANTE_PASSWORD || 'Estudiante123!';
  const emails = (process.env.ESTUDIANTES_DEMO || 'ana@escuela.mx,luis@escuela.mx')
    .split(',').map((e) => e.trim().toLowerCase()).filter(Boolean);
  const passwordHash = await hashPassword(clave);
  for (const email of emails) {
    const est = await prisma.estudiante.findUnique({ where: { email }, include: { usuario: true } });
    if (est && !est.usuario) {
      await prisma.usuario.create({ data: { email, passwordHash, rol: 'ESTUDIANTE', estudianteId: est.id } });
      console.log(`Acceso de estudiante de prueba creado: ${email}`);
    }
  }
}

const PORT = Number(process.env.PORT) || 3000;
asegurarAdmin()
  .then(asegurarCuentasDemo)
  .then(() => app.listen(PORT, () => console.log(`Control de Estudiantes listo en http://localhost:${PORT}`)))
  .catch((e) => {
    console.error('No se pudo iniciar. ¿Ya ejecutaste "npx prisma db push" y configuraste .env?\n', e.message);
    process.exit(1);
  });
