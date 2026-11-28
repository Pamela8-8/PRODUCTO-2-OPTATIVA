from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

EMAIL_RE = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


# ---------- Autenticación ----------
class RegistroIn(BaseModel):
    nombre: str = Field(min_length=2, max_length=80)
    email: str = Field(pattern=EMAIL_RE, max_length=120)
    password: str = Field(min_length=6, max_length=72)


class LoginIn(BaseModel):
    email: str = Field(max_length=120)
    password: str = Field(max_length=72)


class UsuarioOut(BaseModel):
    id: int
    nombre: str
    email: str
    rol: str
    model_config = ConfigDict(from_attributes=True)


class UsuarioAdminOut(UsuarioOut):
    total_tareas: int = 0


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    usuario: UsuarioOut


class RolIn(BaseModel):
    rol: str = Field(pattern="^(admin|usuario)$")


# ---------- Tareas ----------
class TareaBase(BaseModel):
    titulo: str = Field(min_length=1, max_length=100)
    descripcion: Optional[str] = Field(default=None, max_length=255)
    completada: Optional[bool] = False


class TareaCreate(TareaBase):
    pass


class TareaUpdate(BaseModel):
    titulo: Optional[str] = Field(default=None, min_length=1, max_length=100)
    descripcion: Optional[str] = Field(default=None, max_length=255)
    completada: Optional[bool] = None


class TareaResponse(TareaBase):
    id: int
    usuario_id: Optional[int] = None
    propietario: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)
