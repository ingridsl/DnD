import logging
import os
from pathlib import Path

import pyodbc
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware


load_dotenv(Path(__file__).with_name(".env"))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="DnD - Mesa do Mestre")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


def get_connection_string() -> str:
    required_settings = {
        "DB_SERVER": os.getenv("DB_SERVER", "localhost,1433"),
        "DB_NAME": os.getenv("DB_NAME", "DnD"),
        "DB_USER": os.getenv("DB_USER"),
        "DB_PASSWORD": os.getenv("DB_PASSWORD"),
    }
    missing_settings = [name for name, value in required_settings.items() if not value]
    if missing_settings:
        raise RuntimeError(f"Variáveis de banco ausentes: {', '.join(missing_settings)}")

    driver = os.getenv("DB_DRIVER", "ODBC Driver 17 for SQL Server")
    return (
        f"DRIVER={{{driver}}};"
        f"SERVER={required_settings['DB_SERVER']};"
        f"DATABASE={required_settings['DB_NAME']};"
        f"UID={required_settings['DB_USER']};"
        f"PWD={required_settings['DB_PASSWORD']};"
        "Encrypt=no;"
    )


@app.get("/api/status")
def get_status() -> dict[str, str]:
    try:
        with pyodbc.connect(get_connection_string(), timeout=3) as connection:
            connection.execute("SELECT 1")
    except (pyodbc.Error, RuntimeError) as error:
        logger.exception("Falha ao verificar a conexão com o banco de dados")
        raise HTTPException(
            status_code=503,
            detail="Não foi possível conectar ao banco. Confira a configuração e tente novamente.",
        ) from error

    return {"message": "Olá, mestre!", "database": "connected"}


@app.get("/api/monsters")
def list_monsters(
    q: str = Query(default="", max_length=100),
    creature_type: str = Query(default="", alias="type", max_length=80),
    cr_min: float | None = Query(default=None, ge=0, le=30),
    cr_max: float | None = Query(default=None, ge=0, le=30),
    xp_min: int | None = Query(default=None, ge=0),
    xp_max: int | None = Query(default=None, ge=0),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> dict[str, object]:
    filters = []
    parameters: list[object] = []

    if q.strip():
        filters.append("(NameEnglish LIKE ? OR NamePortuguese LIKE ?)")
        search_term = f"%{q.strip()}%"
        parameters.extend([search_term, search_term])
    if creature_type.strip():
        filters.append("CreatureType LIKE ?")
        parameters.append(f"%{creature_type.strip()}%")
    if cr_min is not None:
        filters.append("ChallengeRating >= ?")
        parameters.append(cr_min)
    if cr_max is not None:
        filters.append("ChallengeRating <= ?")
        parameters.append(cr_max)
    if xp_min is not None:
        filters.append("Experience >= ?")
        parameters.append(xp_min)
    if xp_max is not None:
        filters.append("Experience <= ?")
        parameters.append(xp_max)

    where_clause = f" WHERE {' AND '.join(filters)}" if filters else ""
    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            cursor.execute(
                f"SELECT COUNT(*) FROM dbo.MonsterCatalog{where_clause}",
                parameters,
            )
            total = cursor.fetchone()[0]

            offset = (page - 1) * page_size
            cursor.execute(
                "SELECT MonsterId, NameEnglish, NamePortuguese, CreatureType, "
                "ChallengeRating, Experience, PageEnglish, PagePortuguese, SourceKey "
                f"FROM dbo.MonsterCatalog{where_clause} "
                "ORDER BY NameEnglish OFFSET ? ROWS FETCH NEXT ? ROWS ONLY",
                parameters + [offset, page_size],
            )
            monsters = [
                {
                    "id": row.MonsterId,
                    "name_en": row.NameEnglish,
                    "name_pt": row.NamePortuguese,
                    "type": row.CreatureType,
                    "cr": float(row.ChallengeRating) if row.ChallengeRating is not None else None,
                    "xp": row.Experience,
                    "page_en": row.PageEnglish,
                    "page_pt": row.PagePortuguese,
                    "source": row.SourceKey,
                }
                for row in cursor.fetchall()
            ]
    except pyodbc.Error as error:
        logger.exception("Falha ao consultar o catálogo de monstros")
        raise HTTPException(
            status_code=503,
            detail="Não foi possível consultar o catálogo de monstros.",
        ) from error

    return {
        "results": monsters,
        "total": total,
        "page": page,
        "page_size": page_size,
    }
