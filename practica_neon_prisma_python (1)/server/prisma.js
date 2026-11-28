// Una sola instancia de PrismaClient para todo el servidor
const { PrismaClient } = require('@prisma/client');
module.exports = new PrismaClient();
