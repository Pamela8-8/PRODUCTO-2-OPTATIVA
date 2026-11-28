import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, text
from sqlalchemy.orm import Session, joinedload

import models
import schemas
from auth import (crear_token, hash_password, solo_admin, usuario_actual,
                  verify_password)
from database import SessionLocal, engine, get_db

load_dotenv()


def iniciar_bd():
    """Crea tablas, agrega la columna usuario_id a 'tareas' si venía de la versión
    sin login, y asegura que exista el administrador inicial."""
    models.Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        conn.execute(text(
            "ALTER TABLE tareas ADD COLUMN IF NOT EXISTS usuario_id INTEGER "
            "REFERENCES usuarios_tareas(id) ON DELETE CASCADE"))
        conn.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_tareas_usuario_id ON tareas (usuario_id)"))

    admin_email = os.getenv("ADMIN_EMAIL", "admin@tareas.com").strip().lower()
    admin_password = os.getenv("ADMIN_PASSWORD", "Admin123!")
    admin_nombre = os.getenv("ADMIN_NOMBRE", "Administrador")
    with SessionLocal() as db:
        admin = db.query(models.Usuario).filter(models.Usuario.email == admin_email).first()
        if not admin:
            admin = models.Usuario(nombre=admin_nombre, email=admin_email,
                                   password_hash=hash_password(admin_password), rol="admin")
            db.add(admin)
            db.commit()
            db.refresh(admin)
        # Las tareas creadas antes del login (sin dueño) pasan al administrador
        db.query(models.Tarea).filter(models.Tarea.usuario_id.is_(None)).update(
            {models.Tarea.usuario_id: admin.id}, synchronize_session=False)
        db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    iniciar_bd()
    yield


app = FastAPI(title="Gestor de Tareas con JWT - FastAPI + Neon", version="2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],           # el token viaja en el header, no en cookies
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/app/")


# =====================  AUTENTICACIÓN  =====================
@app.post("/auth/register", response_model=schemas.TokenOut, status_code=201, tags=["Auth"])
def registrar(datos: schemas.RegistroIn, db: Session = Depends(get_db)):
    email = datos.email.strip().lower()
    if db.query(models.Usuario).filter(models.Usuario.email == email).first():
        raise HTTPException(status_code=409, detail="Ya existe una cuenta con ese correo.")
    # El registro público SIEMPRE crea rol "usuario"; admin solo lo asigna otro admin.
    usuario = models.Usuario(nombre=datos.nombre.strip(), email=email,
                             password_hash=hash_password(datos.password), rol="usuario")
    db.add(usuario)
    db.commit()
    db.refresh(usuario)
    return {"access_token": crear_token(usuario), "token_type": "bearer", "usuario": usuario}


@app.post("/auth/login", response_model=schemas.TokenOut, tags=["Auth"])
def login(datos: schemas.LoginIn, db: Session = Depends(get_db)):
    usuario = db.query(models.Usuario).filter(
        models.Usuario.email == datos.email.strip().lower()).first()
    if not usuario or not verify_password(datos.password, usuario.password_hash):
        raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos.")
    return {"access_token": crear_token(usuario), "token_type": "bearer", "usuario": usuario}


@app.get("/auth/me", response_model=schemas.UsuarioOut, tags=["Auth"])
def perfil(usuario: models.Usuario = Depends(usuario_actual)):
    return usuario


# =====================  USUARIOS (solo admin)  =====================
@app.get("/usuarios", response_model=list[schemas.UsuarioAdminOut], tags=["Usuarios"])
def listar_usuarios(db: Session = Depends(get_db), _: models.Usuario = Depends(solo_admin)):
    conteos = dict(db.query(models.Tarea.usuario_id, func.count(models.Tarea.id))
                   .group_by(models.Tarea.usuario_id).all())
    usuarios = db.query(models.Usuario).order_by(models.Usuario.id).all()
    return [schemas.UsuarioAdminOut(id=u.id, nombre=u.nombre, email=u.email, rol=u.rol,
                                    total_tareas=conteos.get(u.id, 0)) for u in usuarios]


@app.patch("/usuarios/{usuario_id}/rol", response_model=schemas.UsuarioOut, tags=["Usuarios"])
def cambiar_rol(usuario_id: int, datos: schemas.RolIn, db: Session = Depends(get_db),
                admin: models.Usuario = Depends(solo_admin)):
    if usuario_id == admin.id:
        raise HTTPException(status_code=400, detail="No puedes cambiar tu propio rol.")
    usuario = db.get(models.Usuario, usuario_id)
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado.")
    usuario.rol = datos.rol
    db.commit()
    db.refresh(usuario)
    return usuario


@app.delete("/usuarios/{usuario_id}", status_code=204, tags=["Usuarios"])
def eliminar_usuario(usuario_id: int, db: Session = Depends(get_db),
                     admin: models.Usuario = Depends(solo_admin)):
    if usuario_id == admin.id:
        raise HTTPException(status_code=400, detail="No puedes eliminar tu propia cuenta.")
    usuario = db.get(models.Usuario, usuario_id)
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado.")
    db.delete(usuario)   # sus tareas se eliminan en cascada
    db.commit()
    return None


# =====================  TAREAS  =====================
def _tarea_permitida(db: Session, usuario: models.Usuario, tarea_id: int):
    """Un usuario solo ve sus tareas; el admin ve todas. Si no es suya responde 404
    (no revela si existe)."""
    q = db.query(models.Tarea).options(joinedload(models.Tarea.usuario)).filter(
        models.Tarea.id == tarea_id)
    if usuario.rol != "admin":
        q = q.filter(models.Tarea.usuario_id == usuario.id)
    tarea = q.first()
    if not tarea:
        raise HTTPException(status_code=404, detail="Tarea no encontrada")
    return tarea


# 1. CREATE
@app.post("/tareas/", response_model=schemas.TareaResponse,
          status_code=status.HTTP_201_CREATED, tags=["Tareas"])
def crear_tarea(tarea: schemas.TareaCreate, db: Session = Depends(get_db),
                usuario: models.Usuario = Depends(usuario_actual)):
    nueva = models.Tarea(**tarea.model_dump(), usuario_id=usuario.id)
    db.add(nueva)
    db.commit()
    db.refresh(nueva)
    return nueva


def _base_query(db: Session, usuario: models.Usuario):
    q = db.query(models.Tarea)
    if usuario.rol != "admin":
        q = q.filter(models.Tarea.usuario_id == usuario.id)
    return q


# Resumen para las tarjetas del panel (debe ir ANTES de /tareas/{tarea_id})
@app.get("/tareas/resumen", tags=["Tareas"])
def resumen_tareas(db: Session = Depends(get_db),
                   usuario: models.Usuario = Depends(usuario_actual)):
    base = _base_query(db, usuario)
    total = base.count()
    completadas = base.filter(models.Tarea.completada.is_(True)).count()
    return {"total": total, "completadas": completadas, "pendientes": total - completadas}


# 2. READ (todas las visibles para el usuario)
@app.get("/tareas/", response_model=list[schemas.TareaResponse], tags=["Tareas"])
def obtener_tareas(skip: int = Query(0, ge=0), limit: int = Query(10, ge=1, le=100),
                   estado: str = Query("todas", pattern="^(todas|pendientes|completadas)$"),
                   db: Session = Depends(get_db),
                   usuario: models.Usuario = Depends(usuario_actual)):
    q = _base_query(db, usuario).options(joinedload(models.Tarea.usuario))
    if estado == "completadas":
        q = q.filter(models.Tarea.completada.is_(True))
    elif estado == "pendientes":
        q = q.filter(models.Tarea.completada.isnot(True))
    return q.order_by(models.Tarea.id.desc()).offset(skip).limit(limit).all()


# 2. READ (una por ID)
@app.get("/tareas/{tarea_id}", response_model=schemas.TareaResponse, tags=["Tareas"])
def obtener_tarea(tarea_id: int, db: Session = Depends(get_db),
                  usuario: models.Usuario = Depends(usuario_actual)):
    return _tarea_permitida(db, usuario, tarea_id)


# 3. UPDATE
@app.put("/tareas/{tarea_id}", response_model=schemas.TareaResponse, tags=["Tareas"])
def actualizar_tarea(tarea_id: int, datos: schemas.TareaUpdate, db: Session = Depends(get_db),
                     usuario: models.Usuario = Depends(usuario_actual)):
    tarea = _tarea_permitida(db, usuario, tarea_id)
    cambios = datos.model_dump(exclude_unset=True)
    if "titulo" in cambios and (cambios["titulo"] is None or not cambios["titulo"].strip()):
        raise HTTPException(status_code=400, detail="El título no puede estar vacío.")
    if cambios.get("completada") is None:
        cambios.pop("completada", None)
    for campo, valor in cambios.items():
        setattr(tarea, campo, valor)
    db.commit()
    db.refresh(tarea)
    return tarea


# 4. DELETE
@app.delete("/tareas/{tarea_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Tareas"])
def borrar_tarea(tarea_id: int, db: Session = Depends(get_db),
                 usuario: models.Usuario = Depends(usuario_actual)):
    tarea = _tarea_permitida(db, usuario, tarea_id)
    db.delete(tarea)
    db.commit()
    return None


# --- Frontend ---
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
if os.path.isdir(STATIC_DIR):
    app.mount("/app", StaticFiles(directory=STATIC_DIR, html=True), name="frontend")


if __name__ == "__main__":
    # Permite ejecutar este archivo directamente (por ejemplo con el botón Run de VS Code)
    import uvicorn
    print("\n  Gestor de Tareas -> abre http://127.0.0.1:8001 en tu navegador\n")
    uvicorn.run(app, host="127.0.0.1", port=8001)
