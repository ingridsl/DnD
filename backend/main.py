import logging
import os
from pathlib import Path
from typing import Literal

import pyodbc
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field


load_dotenv(Path(__file__).with_name(".env"))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="DnD - Mesa do Mestre")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["GET", "PATCH", "POST"],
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
    sort_by: Literal[
        "name_en", "name_pt", "type", "cr", "xp", "page_en", "page_pt"
    ] = Query(default="name_en"),
    sort_direction: Literal["asc", "desc"] = Query(default="asc"),
    incomplete_only: bool = False,
    include_combat: bool = False,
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

    if incomplete_only:
        filters.append(
            "(NamePortuguese IS NULL OR DATALENGTH(NamePortuguese) = 0 "
            "OR CreatureType IS NULL OR DATALENGTH(CreatureType) = 0 "
            "OR ChallengeRating IS NULL OR Experience IS NULL "
            "OR PageEnglish IS NULL OR PagePortuguese IS NULL)"
        )

    where_clause = f" WHERE {' AND '.join(filters)}" if filters else ""
    sort_columns = {
        "name_en": "NameEnglish",
        "name_pt": "NamePortuguese",
        "type": "CreatureType",
        "cr": "ChallengeRating",
        "xp": "Experience",
        "page_en": "PageEnglish",
        "page_pt": "PagePortuguese",
    }
    sort_column = sort_columns[sort_by]
    sort_tie_breaker = "" if sort_column == "NameEnglish" else ", NameEnglish ASC"
    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            cursor.execute(
                f"SELECT COUNT(*) FROM dbo.MonsterCatalog{where_clause}",
                parameters,
            )
            total = cursor.fetchone()[0]

            combat_columns = ""
            if include_combat:
                cursor.execute(
                    "SELECT COL_LENGTH(N'dbo.MonsterCatalog', N'ArmorClass'), "
                    "COL_LENGTH(N'dbo.MonsterCatalog', N'HitPoints')"
                )
                armor_column, hp_column = cursor.fetchone()
                combat_columns = (
                    (", ArmorClass" if armor_column else ", NULL AS ArmorClass")
                    + (", HitPoints" if hp_column else ", NULL AS HitPoints")
                )

            offset = (page - 1) * page_size
            cursor.execute(
                "SELECT MonsterId, NameEnglish, NamePortuguese, CreatureType, "
                f"ChallengeRating, Experience, PageEnglish, PagePortuguese, SourceKey{combat_columns} "
                f"FROM dbo.MonsterCatalog{where_clause} "
                f"ORDER BY CASE WHEN {sort_column} IS NULL THEN 1 ELSE 0 END ASC, "
                f"{sort_column} {sort_direction.upper()}{sort_tie_breaker}, MonsterId ASC "
                "OFFSET ? ROWS FETCH NEXT ? ROWS ONLY",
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
                    **(
                        {"armor_class": row.ArmorClass, "hit_points": row.HitPoints}
                        if include_combat else {}
                    ),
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


class MonsterUpdate(BaseModel):
    creature_type: str | None = Field(default=None, alias="type", max_length=100)
    cr: float | None = Field(default=None, ge=0, le=30)
    xp: int | None = Field(default=None, ge=0)
    page_en: int | None = Field(default=None, ge=1, le=9999)
    page_pt: int | None = Field(default=None, ge=1, le=9999)


class MonsterTypeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)


def initialize_monster_types(cursor) -> None:
    cursor.execute(
        """
        IF OBJECT_ID(N'dbo.MonsterTypes', N'U') IS NULL
            CREATE TABLE dbo.MonsterTypes (
                TypeName NVARCHAR(100) NOT NULL PRIMARY KEY
            );
        INSERT INTO dbo.MonsterTypes (TypeName)
        SELECT DISTINCT LTRIM(RTRIM(CreatureType))
        FROM dbo.MonsterCatalog AS catalog
        WHERE CreatureType IS NOT NULL
          AND LTRIM(RTRIM(CreatureType)) <> ''
          AND NOT EXISTS (
              SELECT 1
              FROM dbo.MonsterTypes AS available
              WHERE available.TypeName = LTRIM(RTRIM(catalog.CreatureType))
          );
        """
    )


@app.get("/api/monster-types")
def list_monster_types() -> dict[str, list[str]]:
    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            initialize_monster_types(cursor)
            cursor.execute("SELECT TypeName FROM dbo.MonsterTypes ORDER BY TypeName")
            types = [row.TypeName for row in cursor.fetchall()]
    except pyodbc.Error as error:
        logger.exception("Falha ao consultar os tipos de monstros")
        raise HTTPException(
            status_code=503,
            detail="Não foi possível consultar os tipos de monstros.",
        ) from error
    return {"results": types}


@app.post("/api/monster-types", status_code=201)
def create_monster_type(monster_type: MonsterTypeCreate) -> dict[str, str]:
    name = monster_type.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="O nome do tipo não pode ficar vazio.")

    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            initialize_monster_types(cursor)
            cursor.execute(
                "SELECT 1 FROM dbo.MonsterTypes WHERE TypeName = ?",
                (name,),
            )
            if cursor.fetchone():
                raise HTTPException(status_code=409, detail="Esse tipo já está cadastrado.")
            cursor.execute("INSERT INTO dbo.MonsterTypes (TypeName) VALUES (?)", (name,))
            connection.commit()
    except pyodbc.Error as error:
        logger.exception("Falha ao cadastrar o tipo de monstro")
        raise HTTPException(
            status_code=503,
            detail="Não foi possível cadastrar o tipo de monstro.",
        ) from error
    return {"name": name}


@app.patch("/api/monsters/{monster_id}")
def update_monster(monster_id: int, update: MonsterUpdate) -> dict[str, object]:
    fields = update.model_dump(exclude_unset=True, by_alias=True)
    if not fields:
        raise HTTPException(status_code=400, detail="Nenhum campo foi enviado para atualização.")

    column_names = {
        "type": "CreatureType",
        "cr": "ChallengeRating",
        "xp": "Experience",
        "page_en": "PageEnglish",
        "page_pt": "PagePortuguese",
    }
    assignments = ", ".join(f"{column_names[name]} = ?" for name in fields)
    parameters = list(fields.values()) + [monster_id]

    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            if fields.get("type") is not None:
                initialize_monster_types(cursor)
                cursor.execute(
                    "SELECT 1 FROM dbo.MonsterTypes WHERE TypeName = ?",
                    (fields["type"],),
                )
                if cursor.fetchone() is None:
                    raise HTTPException(
                        status_code=400,
                        detail="Selecione um tipo cadastrado.",
                    )
            cursor.execute(
                f"UPDATE dbo.MonsterCatalog SET {assignments} WHERE MonsterId = ?",
                parameters,
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Monstro não encontrado.")
            connection.commit()
    except pyodbc.Error as error:
        logger.exception("Falha ao atualizar o monstro %s", monster_id)
        raise HTTPException(
            status_code=503,
            detail="Não foi possível salvar as alterações do monstro.",
        ) from error

    return {"id": monster_id, "updated": True}


class NpcSheetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    role: str = Field(default="", max_length=100)
    location: str = Field(default="", max_length=100)
    armor_class: int | None = Field(default=None, ge=0, le=999)
    hit_points: int | None = Field(default=None, ge=0, le=99999)
    xp: int | None = Field(default=None, ge=0, le=2147483647)
    notes: str = Field(default="", max_length=2000)


def initialize_npc_sheets(cursor) -> None:
    cursor.execute(
        """
        IF COL_LENGTH(N'dbo.NpcSheets', N'Experience') IS NULL
        BEGIN
            DECLARE @lock_result INT;
            EXEC @lock_result = sys.sp_getapplock
                @Resource = N'dbo.NpcSheets initialization',
                @LockMode = N'Exclusive',
                @LockOwner = N'Transaction',
                @LockTimeout = 5000;
            IF @lock_result < 0
                THROW 50001, 'Could not initialize NpcSheets.', 1;

            IF OBJECT_ID(N'dbo.NpcSheets', N'U') IS NULL
                CREATE TABLE dbo.NpcSheets (
                    NpcId INT IDENTITY(1,1) PRIMARY KEY,
                    Name NVARCHAR(100) NOT NULL,
                    Role NVARCHAR(100) NULL,
                    Location NVARCHAR(100) NULL,
                    ArmorClass INT NULL,
                    HitPoints INT NULL,
                    Experience INT NULL,
                    Notes NVARCHAR(2000) NULL
                );
            ELSE IF COL_LENGTH(N'dbo.NpcSheets', N'Experience') IS NULL
                ALTER TABLE dbo.NpcSheets ADD Experience INT NULL;
        END;
        """
    )


@app.post("/api/npcs", status_code=201)
def create_npc_sheet(sheet: NpcSheetCreate) -> dict[str, int | str]:
    name = sheet.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Informe o nome do NPC.")

    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            initialize_npc_sheets(cursor)
            cursor.execute(
                """
                INSERT INTO dbo.NpcSheets
                    (Name, Role, Location, ArmorClass, HitPoints, Experience, Notes)
                OUTPUT INSERTED.NpcId
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name,
                    sheet.role.strip() or None,
                    sheet.location.strip() or None,
                    sheet.armor_class,
                    sheet.hit_points,
                    sheet.xp,
                    sheet.notes.strip() or None,
                ),
            )
            npc_id = cursor.fetchone()[0]
            connection.commit()
    except (pyodbc.Error, RuntimeError) as error:
        logger.exception("Falha ao salvar a ficha de NPC")
        raise HTTPException(
            status_code=503,
            detail="N?o foi poss?vel salvar a ficha. Tente novamente.",
        ) from error

    return {"id": npc_id, "name": name}
