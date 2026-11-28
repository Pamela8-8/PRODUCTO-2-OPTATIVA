import os
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timedelta, timezone

import base64
import hashlib
import hmac
import secrets

import jwt
import psycopg2
from psycopg2 import errors
from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
JWT_SECRET = os.getenv("JWT_SECRET")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "480"))
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

if not DATABASE_URL:
    raise RuntimeError("Falta DATABASE_URL en el archivo .env (cadena de conexión de Neon).")
if not JWT_SECRET or len(JWT_SECRET) < 16:
    raise RuntimeError("Falta JWT_SECRET (mínimo 16 caracteres) en el archivo .env")

_ITER = 600_000
ROL_ADMIN = "administrador"
ROL_ALMACEN = "almacenista"
ROLES = (ROL_ADMIN, ROL_ALMACEN)

bearer = HTTPBearer(auto_error=False)

# --- POOL DE CONEXIONES ---
db_pool = None


def hash_password(password: str) -> str:
    """PBKDF2-SHA256 con sal aleatoria (solo librería estándar: no requiere instalar nada)."""
    sal = secrets.token_bytes(16)
    h = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), sal, _ITER)
    return f"pbkdf2_sha256${_ITER}${base64.b64encode(sal).decode()}${base64.b64encode(h).decode()}"


def verify_password(password: str, guardado: str) -> bool:
    try:
        _, iteraciones, sal, h = guardado.split("$")
        calculado = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), base64.b64decode(sal), int(iteraciones))
        return hmac.compare_digest(calculado, base64.b64decode(h))
    except (ValueError, TypeError):
        return False


def iniciar_bd():
    """Crea la tabla de usuarios, la columna de auditoría en el historial y el admin inicial.
    Es idempotente: se puede ejecutar en cada arranque."""
    conn = db_pool.getconn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """CREATE TABLE IF NOT EXISTS usuarios_inventario (
                       id_usuario    SERIAL PRIMARY KEY,
                       nombre        VARCHAR(100) NOT NULL,
                       email         VARCHAR(120) NOT NULL UNIQUE,
                       password_hash VARCHAR(100) NOT NULL,
                       rol           VARCHAR(20)  NOT NULL CHECK (rol IN ('administrador','almacenista')),
                       activo        BOOLEAN      NOT NULL DEFAULT TRUE,
                       creado        TIMESTAMPTZ  NOT NULL DEFAULT NOW()
                   );"""
            )
            # Quién hizo cada movimiento (columna opcional: los movimientos viejos quedan en NULL)
            cur.execute(
                """ALTER TABLE historial_inventario
                   ADD COLUMN IF NOT EXISTS id_usuario INTEGER
                   REFERENCES usuarios_inventario(id_usuario) ON DELETE SET NULL;"""
            )
            # El administrador SIEMPRE queda sincronizado con el .env en cada arranque:
            # si ya existía (con otra contraseña, desactivado o con otro rol) se corrige;
            # si no existe, se crea. Así el acceso como admin nunca falla.
            admin_email = os.getenv("ADMIN_EMAIL", "admin@inventario.com").strip().lower()
            admin_pass = os.getenv("ADMIN_PASSWORD", "Admin123!").strip()
            cur.execute("SELECT id_usuario FROM usuarios_inventario WHERE email = %s;", (admin_email,))
            if cur.fetchone():
                cur.execute(
                    "UPDATE usuarios_inventario SET password_hash = %s, rol = %s, activo = TRUE "
                    "WHERE email = %s;",
                    (hash_password(admin_pass), ROL_ADMIN, admin_email),
                )
            else:
                cur.execute(
                    "INSERT INTO usuarios_inventario (nombre, email, password_hash, rol) "
                    "VALUES (%s, %s, %s, %s);",
                    (os.getenv("ADMIN_NOMBRE", "Administrador"), admin_email,
                     hash_password(admin_pass), ROL_ADMIN),
                )
            print(f"  Admin listo -> {admin_email}")
            # Cuenta de almacenista de prueba (bórrala o cámbiala desde la pestaña Usuarios)
            almacen_email = os.getenv("ALMACEN_EMAIL", "almacen@inventario.com").strip().lower()
            cur.execute("SELECT 1 FROM usuarios_inventario WHERE email = %s;", (almacen_email,))
            if not cur.fetchone():
                cur.execute(
                    "INSERT INTO usuarios_inventario (nombre, email, password_hash, rol) "
                    "VALUES (%s, %s, %s, %s);",
                    (os.getenv("ALMACEN_NOMBRE", "Almacenista"), almacen_email,
                     hash_password(os.getenv("ALMACEN_PASSWORD", "Almacen123!")), ROL_ALMACEN),
                )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        db_pool.putconn(conn)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global db_pool
    db_pool = ThreadedConnectionPool(1, 10, dsn=DATABASE_URL, cursor_factory=RealDictCursor)
    iniciar_bd()
    yield
    if db_pool:
        db_pool.closeall()


app = FastAPI(
    title="API de Inventario - Neon Cloud",
    description="Backend conectado a PostgreSQL con JWT y roles: administrador y almacenista.",
    version="3.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@contextmanager
def get_cursor(commit: bool = False):
    """Entrega un cursor del pool. Hace commit si commit=True, rollback si hay error
    y siempre devuelve la conexión al pool."""
    if db_pool is None:
        raise HTTPException(status_code=503, detail="Pool de conexiones no inicializado.")
    conn = db_pool.getconn()
    try:
        with conn.cursor() as cursor:
            yield cursor
        if commit:
            conn.commit()
    except HTTPException:
        conn.rollback()
        raise
    except errors.UniqueViolation:
        conn.rollback()
        raise HTTPException(
            status_code=409,
            detail="Ya existe un registro con ese valor único (código de barras, correo, nombre...).",
        )
    except errors.ForeignKeyViolation:
        conn.rollback()
        raise HTTPException(
            status_code=409,
            detail="Operación no permitida: el registro está relacionado con otros datos "
                   "o hace referencia a un elemento que no existe.",
        )
    except errors.RaiseException as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=(e.pgerror or str(e)).split("\n")[0])
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=f"Error interno: {str(e)}")
    finally:
        db_pool.putconn(conn)


# --- MODELOS ---
class MovimientoInventario(BaseModel):
    id_producto: int
    tipo_movimiento: str
    cantidad: int
    motivo: str


class CategoriaIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)


class ProveedorIn(BaseModel):
    nombre_empresa: str = Field(min_length=1)
    contacto_nombre: str | None = None
    telefono: str | None = None
    email: str | None = None
    direccion: str | None = None


class ProductoBase(BaseModel):
    codigo_barras: str = Field(min_length=1)
    nombre: str = Field(min_length=1)
    descripcion: str | None = None
    id_categoria: int | None = None
    id_proveedor: int | None = None
    precio_compra: float = Field(ge=0)
    precio_venta: float = Field(ge=0)
    stock_minimo: int = Field(default=5, ge=0)


class ProductoCreate(ProductoBase):
    stock_actual: int = Field(default=0, ge=0)


class ProductoUpdate(ProductoBase):
    # El stock NO se edita aquí: se modifica con /movimientos para dejar historial.
    pass


class LoginIn(BaseModel):
    email: str = Field(max_length=120)
    password: str = Field(max_length=72)
    # Rol con el que la persona dice querer entrar; el servidor comprueba que su cuenta lo tenga
    rol: str | None = Field(default=None, pattern="^(administrador|almacenista)$")


class UsuarioCreate(BaseModel):
    nombre: str = Field(min_length=2, max_length=100)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=120)
    password: str = Field(min_length=6, max_length=72)
    rol: str = Field(pattern="^(administrador|almacenista)$")


class UsuarioUpdate(BaseModel):
    nombre: str = Field(min_length=2, max_length=100)
    rol: str = Field(pattern="^(administrador|almacenista)$")
    activo: bool = True
    password: str | None = Field(default=None, min_length=6, max_length=72)


def crear_token(usuario: dict) -> str:
    ahora = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": str(usuario["id_usuario"]), "rol": usuario["rol"], "iat": ahora,
         "exp": ahora + timedelta(minutes=JWT_EXPIRE_MINUTES)},
        JWT_SECRET, algorithm=JWT_ALGORITHM,
    )


def usuario_actual(cred: HTTPAuthorizationCredentials = Depends(bearer)) -> dict:
    error = HTTPException(status_code=401, detail="Sesión inválida o expirada. Inicia sesión de nuevo.",
                          headers={"WWW-Authenticate": "Bearer"})
    if cred is None:
        raise error
    try:
        payload = jwt.decode(cred.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        id_usuario = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise error
    # El rol y el estado se leen de la BD: si el admin cambia o desactiva a alguien, aplica ya.
    with get_cursor() as cur:
        cur.execute("SELECT id_usuario, nombre, email, rol, activo FROM usuarios_inventario "
                    "WHERE id_usuario = %s;", (id_usuario,))
        usuario = cur.fetchone()
    if not usuario or not usuario["activo"]:
        raise error
    return usuario


def requiere_roles(*roles: str):
    def dependencia(usuario: dict = Depends(usuario_actual)) -> dict:
        if usuario["rol"] not in roles:
            raise HTTPException(status_code=403, detail="No tienes permiso para realizar esta acción.")
        return usuario
    return dependencia


# Atajos de permisos
cualquier_rol = requiere_roles(*ROLES)          # administrador o almacenista (solo lectura / movimientos)
solo_admin = requiere_roles(ROL_ADMIN)          # altas, bajas y cambios de catálogo


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/app/")


# =====================  CATEGORÍAS  =====================
@app.get("/categorias", tags=["Categorías"])
def listar_categorias(usuario: dict = Depends(cualquier_rol)):
    with get_cursor() as cur:
        cur.execute("SELECT id_categoria, nombre FROM categorias ORDER BY nombre;")
        return {"categorias": cur.fetchall()}


@app.post("/categorias", tags=["Categorías"], status_code=201)
def crear_categoria(cat: CategoriaIn, _: dict = Depends(solo_admin)):
    with get_cursor(commit=True) as cur:
        cur.execute(
            "INSERT INTO categorias (nombre) VALUES (%s) RETURNING id_categoria, nombre;",
            (cat.nombre.strip(),),
        )
        return {"mensaje": "Categoría creada con éxito", "categoria": cur.fetchone()}


@app.put("/categorias/{id_categoria}", tags=["Categorías"])
def actualizar_categoria(id_categoria: int, cat: CategoriaIn, _: dict = Depends(solo_admin)):
    with get_cursor(commit=True) as cur:
        cur.execute(
            "UPDATE categorias SET nombre = %s WHERE id_categoria = %s RETURNING id_categoria, nombre;",
            (cat.nombre.strip(), id_categoria),
        )
        fila = cur.fetchone()
        if not fila:
            raise HTTPException(status_code=404, detail="Categoría no encontrada.")
        return {"mensaje": "Categoría actualizada", "categoria": fila}


@app.delete("/categorias/{id_categoria}", tags=["Categorías"])
def eliminar_categoria(id_categoria: int, _: dict = Depends(solo_admin)):
    with get_cursor(commit=True) as cur:
        cur.execute("DELETE FROM categorias WHERE id_categoria = %s RETURNING id_categoria;", (id_categoria,))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Categoría no encontrada.")
        return {"mensaje": "Categoría eliminada"}


# =====================  PROVEEDORES  =====================
@app.get("/proveedores", tags=["Proveedores"])
def listar_proveedores(usuario: dict = Depends(cualquier_rol)):
    with get_cursor() as cur:
        cur.execute(
            "SELECT id_proveedor, nombre_empresa, contacto_nombre, telefono, email, direccion "
            "FROM proveedores ORDER BY nombre_empresa;"
        )
        return {"proveedores": cur.fetchall()}


@app.post("/proveedores", tags=["Proveedores"], status_code=201)
def crear_proveedor(prov: ProveedorIn, _: dict = Depends(solo_admin)):
    with get_cursor(commit=True) as cur:
        cur.execute(
            """INSERT INTO proveedores (nombre_empresa, contacto_nombre, telefono, email, direccion)
               VALUES (%s, %s, %s, %s, %s)
               RETURNING id_proveedor, nombre_empresa;""",
            (prov.nombre_empresa, prov.contacto_nombre, prov.telefono, prov.email, prov.direccion),
        )
        return {"mensaje": "Proveedor registrado con éxito", "proveedor": cur.fetchone()}


@app.put("/proveedores/{id_proveedor}", tags=["Proveedores"])
def actualizar_proveedor(id_proveedor: int, prov: ProveedorIn, _: dict = Depends(solo_admin)):
    with get_cursor(commit=True) as cur:
        cur.execute(
            """UPDATE proveedores
               SET nombre_empresa = %s, contacto_nombre = %s, telefono = %s, email = %s, direccion = %s
               WHERE id_proveedor = %s
               RETURNING id_proveedor, nombre_empresa;""",
            (prov.nombre_empresa, prov.contacto_nombre, prov.telefono, prov.email, prov.direccion, id_proveedor),
        )
        fila = cur.fetchone()
        if not fila:
            raise HTTPException(status_code=404, detail="Proveedor no encontrado.")
        return {"mensaje": "Proveedor actualizado", "proveedor": fila}


@app.delete("/proveedores/{id_proveedor}", tags=["Proveedores"])
def eliminar_proveedor(id_proveedor: int, _: dict = Depends(solo_admin)):
    with get_cursor(commit=True) as cur:
        cur.execute("DELETE FROM proveedores WHERE id_proveedor = %s RETURNING id_proveedor;", (id_proveedor,))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Proveedor no encontrado.")
        return {"mensaje": "Proveedor eliminado"}


# =====================  PRODUCTOS  =====================
@app.get("/productos", tags=["Productos"])
def obtener_inventario(usuario: dict = Depends(cualquier_rol)):
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT p.id_producto, p.codigo_barras, p.nombre AS producto, p.descripcion,
                   p.id_categoria, c.nombre AS categoria,
                   p.id_proveedor, prov.nombre_empresa AS proveedor,
                   p.stock_actual, p.stock_minimo, p.precio_compra, p.precio_venta
            FROM productos p
            LEFT JOIN categorias c ON p.id_categoria = c.id_categoria
            LEFT JOIN proveedores prov ON p.id_proveedor = prov.id_proveedor
            ORDER BY p.id_producto DESC;
            """
        )
        return {"productos": cur.fetchall()}


@app.get("/productos/alertas", tags=["Productos"])
def obtener_alertas_stock(usuario: dict = Depends(cualquier_rol)):
    with get_cursor() as cur:
        cur.execute(
            "SELECT id_producto, codigo_barras, nombre, stock_actual, stock_minimo "
            "FROM productos WHERE stock_actual <= stock_minimo;"
        )
        return {"alertas_stock": cur.fetchall()}


@app.post("/productos", tags=["Productos"], status_code=201)
def crear_producto(prod: ProductoCreate, _: dict = Depends(solo_admin)):
    with get_cursor(commit=True) as cur:
        cur.execute(
            """INSERT INTO productos
                   (codigo_barras, nombre, descripcion, id_categoria, id_proveedor,
                    precio_compra, precio_venta, stock_actual, stock_minimo)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
               RETURNING id_producto, nombre, stock_actual;""",
            (prod.codigo_barras, prod.nombre, prod.descripcion, prod.id_categoria, prod.id_proveedor,
             prod.precio_compra, prod.precio_venta, prod.stock_actual, prod.stock_minimo),
        )
        return {"mensaje": "Producto creado con éxito", "producto": cur.fetchone()}


@app.put("/productos/{id_producto}", tags=["Productos"])
def actualizar_producto(id_producto: int, prod: ProductoUpdate, _: dict = Depends(solo_admin)):
    with get_cursor(commit=True) as cur:
        cur.execute(
            """UPDATE productos
               SET codigo_barras = %s, nombre = %s, descripcion = %s, id_categoria = %s,
                   id_proveedor = %s, precio_compra = %s, precio_venta = %s, stock_minimo = %s
               WHERE id_producto = %s
               RETURNING id_producto, nombre, stock_actual;""",
            (prod.codigo_barras, prod.nombre, prod.descripcion, prod.id_categoria, prod.id_proveedor,
             prod.precio_compra, prod.precio_venta, prod.stock_minimo, id_producto),
        )
        fila = cur.fetchone()
        if not fila:
            raise HTTPException(status_code=404, detail="Producto no encontrado.")
        return {"mensaje": "Producto actualizado", "producto": fila}


@app.delete("/productos/{id_producto}", tags=["Productos"])
def eliminar_producto(id_producto: int, _: dict = Depends(solo_admin)):
    with get_cursor(commit=True) as cur:
        cur.execute("DELETE FROM productos WHERE id_producto = %s RETURNING id_producto;", (id_producto,))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Producto no encontrado.")
        return {"mensaje": "Producto eliminado"}


# =====================  MOVIMIENTOS  =====================
@app.post("/movimientos", tags=["Movimientos"])
def registrar_movimiento(movimiento: MovimientoInventario, usuario: dict = Depends(cualquier_rol)):
    tipo = movimiento.tipo_movimiento.upper()
    if tipo not in ("ENTRADA", "SALIDA", "AJUSTE"):
        raise HTTPException(status_code=400, detail="Tipo de movimiento inválido.")
    if tipo == "AJUSTE" and usuario["rol"] != ROL_ADMIN:
        raise HTTPException(status_code=403, detail="Solo un administrador puede hacer ajustes de inventario.")
    if movimiento.cantidad <= 0:
        raise HTTPException(status_code=400, detail="La cantidad debe ser mayor a cero.")

    with get_cursor(commit=True) as cur:
        # 1. Bloquear fila y leer stock
        cur.execute(
            "SELECT stock_actual FROM productos WHERE id_producto = %s FOR UPDATE;",
            (movimiento.id_producto,),
        )
        producto = cur.fetchone()
        if not producto:
            raise HTTPException(status_code=404, detail="Producto no encontrado.")
        stock_actual = producto["stock_actual"]

        # 2. Calcular nuevo stock
        if tipo == "ENTRADA":
            nuevo_stock = stock_actual + movimiento.cantidad
        elif tipo == "SALIDA":
            nuevo_stock = stock_actual - movimiento.cantidad
            if nuevo_stock < 0:
                raise HTTPException(
                    status_code=400,
                    detail=f"Stock insuficiente. Stock actual: {stock_actual}, intentando retirar: {movimiento.cantidad}",
                )
        else:  # AJUSTE: la cantidad es el nuevo stock total
            nuevo_stock = movimiento.cantidad

        # 3. Actualizar stock
        cur.execute(
            "UPDATE productos SET stock_actual = %s WHERE id_producto = %s;",
            (nuevo_stock, movimiento.id_producto),
        )

        # 4. Historial
        cur.execute(
            """INSERT INTO historial_inventario (id_producto, tipo_movimiento, cantidad, motivo, id_usuario)
               VALUES (%s, %s, %s, %s, %s)
               RETURNING id_movimiento, fecha_movimiento;""",
            (movimiento.id_producto, tipo, movimiento.cantidad, movimiento.motivo, usuario["id_usuario"]),
        )
        resultado = cur.fetchone()

        return {
            "mensaje": f"Movimiento '{tipo}' registrado con éxito.",
            "stock_anterior": stock_actual,
            "stock_actual": nuevo_stock,
            "detalle": resultado,
        }


# =====================  HISTORIAL  =====================
@app.get("/movimientos", tags=["Movimientos"])
def historial_movimientos(limite: int = Query(100, ge=1, le=500), usuario: dict = Depends(cualquier_rol)):
    with get_cursor() as cur:
        cur.execute(
            """SELECT h.id_movimiento, h.id_producto, p.nombre AS producto, h.tipo_movimiento,
                      h.cantidad, h.motivo, h.fecha_movimiento, u.nombre AS usuario
               FROM historial_inventario h
               LEFT JOIN productos p ON p.id_producto = h.id_producto
               LEFT JOIN usuarios_inventario u ON u.id_usuario = h.id_usuario
               ORDER BY h.id_movimiento DESC
               LIMIT %s;""",
            (limite,),
        )
        return {"movimientos": cur.fetchall()}


# =====================  AUTENTICACIÓN  =====================
@app.post("/auth/login", tags=["Auth"])
def login(datos: LoginIn):
    with get_cursor() as cur:
        cur.execute("SELECT id_usuario, nombre, email, rol, activo, password_hash "
                    "FROM usuarios_inventario WHERE email = %s;", (datos.email.strip().lower(),))
        u = cur.fetchone()
    if not u or not verify_password(datos.password, u["password_hash"]):
        raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos.")
    if not u["activo"]:
        raise HTTPException(status_code=403, detail="Tu cuenta está desactivada. Contacta al administrador.")
    if datos.rol and datos.rol != u["rol"]:
        raise HTTPException(status_code=403, detail=f"Esta cuenta no es de {datos.rol}. Elige el rol correcto para tu cuenta.")
    return {
        "access_token": crear_token(u),
        "token_type": "bearer",
        "usuario": {"id_usuario": u["id_usuario"], "nombre": u["nombre"], "email": u["email"], "rol": u["rol"]},
    }


@app.get("/auth/me", tags=["Auth"])
def perfil(usuario: dict = Depends(usuario_actual)):
    return usuario


# =====================  USUARIOS (solo administrador)  =====================
@app.get("/usuarios", tags=["Usuarios"])
def listar_usuarios(_: dict = Depends(solo_admin)):
    with get_cursor() as cur:
        cur.execute("SELECT id_usuario, nombre, email, rol, activo, creado "
                    "FROM usuarios_inventario ORDER BY id_usuario;")
        return {"usuarios": cur.fetchall()}


@app.post("/usuarios", tags=["Usuarios"], status_code=201)
def crear_usuario(datos: UsuarioCreate, _: dict = Depends(solo_admin)):
    with get_cursor(commit=True) as cur:
        cur.execute(
            """INSERT INTO usuarios_inventario (nombre, email, password_hash, rol)
               VALUES (%s, %s, %s, %s) RETURNING id_usuario, nombre, email, rol;""",
            (datos.nombre.strip(), datos.email.strip().lower(), hash_password(datos.password), datos.rol),
        )
        return {"mensaje": "Usuario creado con éxito", "usuario": cur.fetchone()}


@app.put("/usuarios/{id_usuario}", tags=["Usuarios"])
def actualizar_usuario(id_usuario: int, datos: UsuarioUpdate, admin: dict = Depends(solo_admin)):
    if id_usuario == admin["id_usuario"] and (datos.rol != ROL_ADMIN or not datos.activo):
        raise HTTPException(status_code=400, detail="No puedes quitarte el rol de administrador ni desactivarte.")
    with get_cursor(commit=True) as cur:
        cur.execute(
            "UPDATE usuarios_inventario SET nombre = %s, rol = %s, activo = %s "
            "WHERE id_usuario = %s RETURNING id_usuario, nombre, email, rol, activo;",
            (datos.nombre.strip(), datos.rol, datos.activo, id_usuario),
        )
        fila = cur.fetchone()
        if not fila:
            raise HTTPException(status_code=404, detail="Usuario no encontrado.")
        if datos.password:
            cur.execute("UPDATE usuarios_inventario SET password_hash = %s WHERE id_usuario = %s;",
                        (hash_password(datos.password), id_usuario))
        return {"mensaje": "Usuario actualizado", "usuario": fila}


@app.delete("/usuarios/{id_usuario}", tags=["Usuarios"])
def eliminar_usuario(id_usuario: int, admin: dict = Depends(solo_admin)):
    if id_usuario == admin["id_usuario"]:
        raise HTTPException(status_code=400, detail="No puedes eliminar tu propia cuenta.")
    with get_cursor(commit=True) as cur:
        cur.execute("DELETE FROM usuarios_inventario WHERE id_usuario = %s RETURNING id_usuario;", (id_usuario,))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Usuario no encontrado.")
        return {"mensaje": "Usuario eliminado"}


# --- ARCHIVOS ESTÁTICOS (frontend en app/static/index.html) ---
STATIC_DIR = os.path.join(BASE_DIR, "static")
if os.path.isdir(STATIC_DIR):
    app.mount("/app", StaticFiles(directory=STATIC_DIR, html=True), name="frontend")

if __name__ == "__main__":
    # Permite ejecutar este archivo directamente (por ejemplo con el botón Run de VS Code)
    import uvicorn
    print("\n  Control de Inventario -> abre http://127.0.0.1:8002 en tu navegador\n")
    uvicorn.run(app, host="127.0.0.1", port=8002)
