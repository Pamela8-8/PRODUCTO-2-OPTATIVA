from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from database import Base


class Usuario(Base):
    # Nombre propio para no chocar con otras tablas "usuarios" si compartes la base
    __tablename__ = "usuarios_tareas"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(80), nullable=False)
    email = Column(String(120), nullable=False, unique=True, index=True)
    password_hash = Column(String(100), nullable=False)
    rol = Column(String(20), nullable=False, default="usuario")  # "admin" | "usuario"
    creado = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    tareas = relationship("Tarea", back_populates="usuario",
                          cascade="all, delete-orphan", passive_deletes=True)


class Tarea(Base):
    __tablename__ = "tareas"

    id = Column(Integer, primary_key=True, index=True)
    titulo = Column(String(100), nullable=False)
    descripcion = Column(String(255), nullable=True)
    completada = Column(Boolean, default=False)
    usuario_id = Column(Integer, ForeignKey("usuarios_tareas.id", ondelete="CASCADE"),
                        nullable=True, index=True)

    usuario = relationship("Usuario", back_populates="tareas")

    @property
    def propietario(self):
        return self.usuario.nombre if self.usuario else None
