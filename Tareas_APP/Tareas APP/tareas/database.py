import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()


def _normalizar(url: str) -> str:
    """Usa siempre el driver psycopg2 (el que instala requirements.txt), sin importar
    cómo venga escrita la cadena de Neon (postgresql://, postgres://, +psycopg...)."""
    url = url.strip().strip('"').strip("'")
    for prefijo in ("postgresql+psycopg2://", "postgresql+psycopg://", "postgresql://", "postgres://"):
        if url.startswith(prefijo):
            return "postgresql+psycopg2://" + url[len(prefijo):]
    return url


_URL = os.getenv("DATABASE_URL")
if not _URL:
    raise RuntimeError("Falta DATABASE_URL en el archivo .env (cadena de conexión de Neon).")
DATABASE_URL = _normalizar(_URL)

# pool_pre_ping evita errores cuando Neon "duerme" la conexión por inactividad
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
