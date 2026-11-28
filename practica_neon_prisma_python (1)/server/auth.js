const jwt = require('jsonwebtoken');
const bcrypt = require('bcryptjs');
const prisma = require('./prisma');

const JWT_SECRET = process.env.JWT_SECRET;
const JWT_EXPIRES_IN = process.env.JWT_EXPIRES_IN || '8h';

function httpError(status, detail) {
  const e = new Error(detail);
  e.status = status;
  return e;
}

const hashPassword = (plain) => bcrypt.hash(plain, 10);
const verifyPassword = (plain, hash) => bcrypt.compare(plain, hash);

function firmarToken(usuario) {
  return jwt.sign({ sub: String(usuario.id), rol: usuario.rol }, JWT_SECRET, { expiresIn: JWT_EXPIRES_IN });
}

// Datos que el frontend puede ver del usuario (nunca el hash)
function usuarioPublico(u) {
  return {
    id: u.id,
    email: u.email,
    rol: u.rol,
    estudianteId: u.estudianteId,
    nombre: u.estudiante ? u.estudiante.nombre : 'Administrador',
  };
}

// Verifica el token y carga al usuario desde la BD, de modo que si lo desactivan
// o le cambian el rol, el cambio aplica de inmediato.
async function autenticar(req, _res, next) {
  try {
    const header = req.headers.authorization || '';
    const [tipo, token] = header.split(' ');
    if (tipo !== 'Bearer' || !token) throw httpError(401, 'Necesitas iniciar sesión.');
    let payload;
    try {
      payload = jwt.verify(token, JWT_SECRET);
    } catch {
      throw httpError(401, 'Sesión inválida o expirada. Inicia sesión de nuevo.');
    }
    const usuario = await prisma.usuario.findUnique({
      where: { id: Number(payload.sub) },
      include: { estudiante: true },
    });
    if (!usuario || !usuario.activo) throw httpError(401, 'Sesión inválida o cuenta desactivada.');
    req.user = usuario;
    next();
  } catch (e) {
    next(e);
  }
}

// Uso: requiereRol('ADMINISTRADOR')  /  requiereRol('ESTUDIANTE')
const requiereRol = (...roles) => (req, _res, next) =>
  roles.includes(req.user.rol) ? next() : next(httpError(403, 'No tienes permiso para realizar esta acción.'));

module.exports = {
  JWT_SECRET, httpError, hashPassword, verifyPassword, firmarToken, usuarioPublico, autenticar, requiereRol,
};
