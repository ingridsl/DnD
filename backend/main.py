import json
import logging
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import quote
from uuid import uuid4

import pyodbc
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator, model_validator


load_dotenv(Path(__file__).with_name(".env"))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="DnD - Mesa do Mestre")

OPEN5E_SPELLS_URL = (
    "https://api.open5e.com/v1/spells/"
    "?document__slug=wotc-srd"
    "&fields=slug,name,level,level_int,school,range,casting_time,duration,components,dnd_class"
    "&limit=1000"
)
DND5E_API_BASE = "https://www.dnd5eapi.co"

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["GET", "PATCH", "POST", "DELETE"],
    allow_headers=["*"],
)


@lru_cache(maxsize=512)
def _get_external_json(url: str) -> dict[str, object]:
    curl = shutil.which("curl.exe") or shutil.which("curl")
    if not curl:
        raise RuntimeError("Instale o curl para consultar as fontes externas.")

    response = subprocess.run(
        [curl, "--fail", "--silent", "--show-error", "--max-time", "10", url],
        capture_output=True,
        check=True,
        timeout=12,
    )
    payload = json.loads(response.stdout)
    if not isinstance(payload, dict):
        raise ValueError("A fonte externa retornou um formato inválido.")
    return payload


def _external_catalog_error(catalog_name: str, error: Exception) -> HTTPException:
    logger.exception("Falha ao carregar o catálogo externo de %s", catalog_name)
    return HTTPException(
        status_code=502,
        detail=f"Não foi possível carregar o catálogo de {catalog_name}. Tente novamente.",
    )


@app.get("/api/spells")
def list_spells() -> dict[str, object]:
    try:
        payload = _get_external_json(OPEN5E_SPELLS_URL)
        results = payload.get("results")
        count = payload.get("count")
        if not isinstance(results, list) or not isinstance(count, int) or count != len(results):
            raise ValueError("A lista de feitiços recebida está incompleta.")
        spells = [
            {
                "id": spell["slug"],
                "name": spell["name"],
                "level": spell["level"],
                "level_number": spell["level_int"],
                "school": spell["school"],
                "range": spell["range"],
                "casting_time": spell["casting_time"],
                "duration": spell["duration"],
                "components": spell["components"],
                "classes": spell["dnd_class"],
                "url": f"https://open5e.com/spells/srd_{quote(spell['slug'], safe='-')}",
            }
            for spell in results
        ]
    except (
        OSError, subprocess.SubprocessError, RuntimeError,
        json.JSONDecodeError, KeyError, TypeError, ValueError,
    ) as error:
        raise _external_catalog_error("feitiços", error) from error

    return {"results": spells, "total": count}


def _equipment_summary(item: dict[str, object]) -> dict[str, object]:
    damage = item.get("damage")
    cost = item.get("cost")
    properties = item.get("properties")
    property_names = [property_["name"] for property_ in properties] \
        if isinstance(properties, list) else []
    weapon_range = item.get("weapon_range")
    attack_ability = None
    if weapon_range:
        if "Finesse" in property_names:
            attack_ability = "FOR ou DES"
        elif weapon_range == "Ranged":
            attack_ability = "DES"
        else:
            attack_ability = "FOR"

    return {
        "name": item["name"],
        "attack_ability": attack_ability,
        "category": item.get("category_range") or item.get("weapon_category"),
        "damage": (
            f"{damage['damage_dice']} {damage['damage_type']['name']}"
            if isinstance(damage, dict) and damage.get("damage_dice")
            else None
        ),
        "range": item.get("weapon_range"),
        "armor_class": item.get("armor_class", {}).get("base")
        if isinstance(item.get("armor_class"), dict)
        else None,
        "cost": f"{cost['quantity']} {cost['unit']}" if isinstance(cost, dict) else None,
        "weight": item.get("weight"),
        "properties": property_names,
        "url": f"{DND5E_API_BASE}{item['url']}",
    }


@app.get("/api/equipment/{kind}")
def list_equipment(kind: Literal["weapons", "shields"]) -> dict[str, object]:
    try:
        if kind == "shields":
            shield = _get_external_json(f"{DND5E_API_BASE}/api/2014/equipment/shield")
            results = [_equipment_summary(shield)]
        else:
            category = _get_external_json(
                f"{DND5E_API_BASE}/api/2014/equipment-categories/weapon"
            )
            listed_items = category.get("equipment")
            if not isinstance(listed_items, list):
                raise ValueError("A fonte externa retornou uma lista de armas inválida.")
            standard_weapons = [
                item for item in listed_items
                if isinstance(item, dict)
                and isinstance(item.get("url"), str)
                and item["url"].startswith("/api/2014/equipment/")
            ]
            with ThreadPoolExecutor(max_workers=8) as executor:
                details = list(executor.map(
                    lambda item: _get_external_json(
                        f"{DND5E_API_BASE}{item['url']}"
                    ),
                    standard_weapons,
                ))
            results = [_equipment_summary(item) for item in details]
    except (
        OSError, subprocess.SubprocessError, RuntimeError,
        json.JSONDecodeError, KeyError, TypeError, ValueError,
    ) as error:
        raise _external_catalog_error("armas e escudos", error) from error

    return {"results": results, "total": len(results)}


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
    homebrew_only: bool = False,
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
            cursor.execute("SELECT COL_LENGTH(N'dbo.MonsterCatalog', N'IsHomebrew')")
            has_homebrew = cursor.fetchone()[0] is not None
            if homebrew_only:
                filters.append("IsHomebrew = 1" if has_homebrew else "1 = 0")
            where_clause = f" WHERE {' AND '.join(filters)}" if filters else ""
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
                f"ChallengeRating, Experience, PageEnglish, PagePortuguese, SourceKey, "
                f"{'IsHomebrew' if has_homebrew else 'CAST(0 AS BIT) AS IsHomebrew'}{combat_columns} "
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
                    "homebrew": bool(row.IsHomebrew),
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
    name_en: str | None = Field(default=None, max_length=200)
    name_pt: str | None = Field(default=None, max_length=200)
    creature_type: str | None = Field(default=None, alias="type", max_length=100)
    cr: float | None = Field(default=None, ge=0, le=30)
    xp: int | None = Field(default=None, ge=0)
    page_en: int | None = Field(default=None, ge=1, le=9999)
    page_pt: int | None = Field(default=None, ge=1, le=9999)

    @field_validator("name_en")
    @classmethod
    def validate_english_name(cls, value: str | None) -> str:
        if value is None or not value.strip():
            raise ValueError("O nome em inglês não pode ficar vazio.")
        return value.strip()

    @field_validator("name_pt")
    @classmethod
    def normalize_portuguese_name(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class MonsterCreate(BaseModel):
    name_en: str = Field(min_length=1, max_length=200)
    name_pt: str | None = Field(default=None, max_length=200)
    homebrew: bool = False

    @field_validator("name_en")
    @classmethod
    def validate_english_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("O nome em inglês não pode ficar vazio.")
        return value.strip()

    @field_validator("name_pt")
    @classmethod
    def normalize_portuguese_name(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


@app.post("/api/monsters", status_code=201)
def create_monster(monster: MonsterCreate) -> dict[str, object]:
    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            cursor.execute(
                """
                IF COL_LENGTH(N'dbo.MonsterCatalog', N'IsHomebrew') IS NULL
                    ALTER TABLE dbo.MonsterCatalog ADD IsHomebrew BIT NOT NULL
                        CONSTRAINT DF_MonsterCatalog_IsHomebrew DEFAULT 0;
                """
            )
            cursor.execute(
                """
                INSERT INTO dbo.MonsterCatalog
                    (SourceKey, SourceSlug, SourceUrl, NameEnglish, NamePortuguese, IsHomebrew)
                OUTPUT INSERTED.MonsterId
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                ("Manual", uuid4().hex, "", monster.name_en, monster.name_pt, monster.homebrew),
            )
            monster_id = cursor.fetchone()[0]
            connection.commit()
    except pyodbc.Error as error:
        logger.exception("Falha ao cadastrar o monstro")
        raise HTTPException(
            status_code=503,
            detail="Não foi possível cadastrar o monstro.",
        ) from error
    return {"id": monster_id}


@app.delete("/api/monsters/{monster_id}")
def delete_monster(monster_id: int) -> dict[str, object]:
    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            cursor.execute("SELECT COL_LENGTH(N'dbo.MonsterCatalog', N'IsHomebrew')")
            has_homebrew = cursor.fetchone()[0] is not None
            if has_homebrew:
                cursor.execute(
                    "DELETE FROM dbo.MonsterCatalog WHERE MonsterId = ? AND IsHomebrew = 1",
                    (monster_id,),
                )
                if cursor.rowcount == 1:
                    connection.commit()
                    return {"id": monster_id, "deleted": True}
                if cursor.rowcount != 0:
                    raise RuntimeError("Não foi possível confirmar a exclusão do monstro.")
            cursor.execute(
                "SELECT 1 FROM dbo.MonsterCatalog WHERE MonsterId = ?", (monster_id,),
            )
            if cursor.fetchone() is not None:
                raise HTTPException(status_code=403, detail="Apenas monstros homebrew podem ser excluídos.")
            raise HTTPException(status_code=404, detail="Monstro não encontrado.")
    except (pyodbc.Error, RuntimeError) as error:
        logger.exception("Falha ao excluir o monstro %s", monster_id)
        raise HTTPException(status_code=503, detail="Não foi possível excluir o monstro.") from error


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
        "name_en": "NameEnglish",
        "name_pt": "NamePortuguese",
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


CharacterClass = Literal[
    "barbarian", "bard", "cleric", "druid", "fighter", "monk",
    "paladin", "ranger", "rogue", "sorcerer", "warlock", "wizard",
]


@app.get("/api/classes/{character_class}/levels/{level}")
def get_class_level(character_class: CharacterClass, level: int) -> dict[str, object]:
    if not 1 <= level <= 20:
        raise HTTPException(status_code=400, detail="O nível deve estar entre 1 e 20.")
    try:
        prefix = f"{DND5E_API_BASE}/api/2014"
        progression = _get_external_json(f"{prefix}/classes/{character_class}/levels/{level}")
        if progression.get("level") != level or not isinstance(progression.get("class_specific"), dict):
            raise ValueError("Progressão de classe inválida.")
        spellcasting = progression.get("spellcasting") or {}
        if not isinstance(spellcasting, dict):
            raise ValueError("Progressão de magia inválida.")
        if spellcasting and (spellcasting.get("cantrips_known", 0) or
                            spellcasting.get("spells_known", 0) or
                            any(spellcasting.get(f"spell_slots_level_{i}", 0) for i in range(1, 10))):
            spell_list = _get_external_json(f"{prefix}/classes/{character_class}/spells")
            all_spells = _get_external_json(f"{prefix}/spells") if character_class == "bard" else spell_list
            for catalog in (spell_list, all_spells):
                if not isinstance(catalog.get("results"), list) or catalog.get("count") != len(catalog["results"]):
                    raise ValueError("Lista de magias incompleta.")
            class_ids = {spell["index"] for spell in spell_list["results"]}
            spells = [
                {"id": spell["index"], "name": spell["name"], "level": spell["level"],
                 "class_spell": spell["index"] in class_ids}
                for spell in all_spells["results"]
            ]
            if any(not isinstance(s["level"], int) or not 0 <= s["level"] <= 9 for s in spells):
                raise ValueError("Nível de magia inválido.")
        else:
            spells = []
    except (
        OSError, subprocess.SubprocessError, RuntimeError,
        json.JSONDecodeError, KeyError, TypeError, ValueError,
    ) as error:
        raise _external_catalog_error("classes e magias", error) from error
    return {
        "class": character_class, "level": level, "spellcasting": spellcasting,
        "class_specific": progression["class_specific"], "spells": spells,
    }


class NpcClassSheet(BaseModel):
    character_class: CharacterClass
    level: int = Field(ge=1, le=20)
    race: str = Field(default="", max_length=100)
    ability_score: int = Field(default=10, ge=1, le=30)
    cantrips: list[str] = Field(default_factory=list, max_length=50)
    known_spells: list[str] = Field(default_factory=list, max_length=100)
    spellbook: list[str] = Field(default_factory=list, max_length=500)
    prepared_spells: list[str] = Field(default_factory=list, max_length=100)
    arcanum: list[str] = Field(default_factory=list, max_length=4)
    slots_remaining: list[int] = Field(default_factory=list, max_length=9)

    @field_validator("cantrips", "known_spells", "spellbook", "prepared_spells", "arcanum")
    @classmethod
    def unique_spell_ids(cls, values: list[str]) -> list[str]:
        if len(values) != len(set(values)) or any(not value or len(value) > 100 for value in values):
            raise ValueError("As magias devem ser identificadas sem duplicatas.")
        return values


class NpcManualSpell(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=200)
    level: int = Field(ge=0, le=9)


class NpcManualSpellcasting(BaseModel):
    spells: list[NpcManualSpell] = Field(default_factory=list, max_length=500)
    slots_maximum: list[int] = Field(min_length=9, max_length=9)
    slots_remaining: list[int] = Field(min_length=9, max_length=9)

    @model_validator(mode="after")
    def validate_spellcasting(self):
        if len({spell.id for spell in self.spells}) != len(self.spells):
            raise ValueError("As magias não podem estar duplicadas.")
        if any(maximum < 0 or maximum > 99 or remaining < 0 or remaining > maximum
               for maximum, remaining in zip(self.slots_maximum, self.slots_remaining)):
            raise ValueError("Os espaços restantes devem estar entre zero e o máximo de cada círculo.")
        return self


class NpcSheetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    role: str = Field(default="", max_length=100)
    location: str = Field(default="", max_length=100)
    armor_class: int | None = Field(default=None, ge=0, le=999)
    hit_points: int | None = Field(default=None, ge=0, le=99999)
    xp: int | None = Field(default=None, ge=0, le=2147483647)
    notes: str = Field(default="", max_length=2000)
    base_type: Literal["custom", "monster", "class"] = "custom"
    monster_id: int | None = Field(default=None, gt=0)
    class_sheet: NpcClassSheet | None = None
    manual_spellcasting: NpcManualSpellcasting | None = None

    @model_validator(mode="after")
    def validate_base(self):
        if (self.base_type == "class") != (self.class_sheet is not None):
            raise ValueError("Informe uma classe apenas para fichas baseadas em classe.")
        if self.base_type != "monster" and self.monster_id is not None:
            raise ValueError("O monstro só pode ser informado para fichas do bestiário.")
        if self.base_type != "monster" and self.manual_spellcasting is not None:
            raise ValueError("Magias manuais são apenas para fichas baseadas em monstros.")
        return self


def validate_class_sheet(sheet: NpcClassSheet) -> None:
    rules = get_class_level(sheet.character_class, sheet.level)
    casting = rules["spellcasting"]
    specific = rules["class_specific"]
    spells = {spell["id"]: spell for spell in rules["spells"]}
    slots = [casting.get(f"spell_slots_level_{i}", 0) for i in range(1, 10)]
    maximum_level = max((i for i, count in enumerate(slots, 1) if count), default=0)
    prepared_classes = {"cleric", "druid", "paladin", "wizard"}
    known_classes = {"bard", "ranger", "sorcerer", "warlock"}

    def reject(message: str) -> None:
        raise HTTPException(status_code=422, detail=message)

    if len(sheet.slots_remaining) not in (0, 9) or any(
        remaining < 0 or remaining > maximum
        for remaining, maximum in zip(sheet.slots_remaining, slots)
    ):
        reject("Os espaços restantes devem estar entre zero e o máximo da classe.")
    if len(sheet.cantrips) > casting.get("cantrips_known", 0):
        reject("Truques selecionados excedem o limite da classe.")
    if any(
        spell_id not in spells or not spells[spell_id]["class_spell"] or spells[spell_id]["level"] != 0
        for spell_id in sheet.cantrips
    ):
        reject("Há truques indisponíveis para esta classe.")
    if sheet.known_spells and sheet.character_class not in known_classes:
        reject("Esta classe não usa uma lista de magias conhecidas.")
    if len(sheet.known_spells) > casting.get("spells_known", 0):
        reject("Magias conhecidas excedem o limite da classe.")
    foreign = []
    for spell_id in sheet.known_spells:
        spell = spells.get(spell_id)
        if not spell or spell["level"] > maximum_level or (
            not spell["class_spell"] and sheet.character_class != "bard"
        ) or (spell["level"] == 0 and (
            sheet.character_class != "bard" or spell_id in sheet.cantrips
        )):
            reject("Há magias conhecidas indisponíveis para esta classe ou nível.")
        if not spell["class_spell"] or spell["level"] == 0:
            foreign.append(spell)
    secrets = [specific.get(f"magical_secrets_max_{i}", 0) for i in (5, 7, 9)]
    if (len(foreign) > sum(secrets)
            or sum(spell["level"] > 5 for spell in foreign) > sum(secrets[1:])
            or sum(spell["level"] > 7 for spell in foreign) > secrets[2]):
        reject("As magias de outras classes excedem os segredos mágicos disponíveis.")
    if sheet.spellbook and sheet.character_class != "wizard":
        reject("Apenas magos usam grimório.")
    if any(
        spell_id not in spells or not spells[spell_id]["class_spell"]
        or not 1 <= spells[spell_id]["level"] <= maximum_level
        for spell_id in sheet.spellbook
    ):
        reject("Há magias indisponíveis no grimório.")
    if sheet.prepared_spells and (sheet.character_class not in prepared_classes or maximum_level == 0):
        reject("Esta classe ainda não prepara magias.")
    modifier = (sheet.ability_score - 10) // 2
    prepared_limit = max(1, (sheet.level // 2 if sheet.character_class == "paladin" else sheet.level) + modifier)
    if len(sheet.prepared_spells) > prepared_limit:
        reject("Magias preparadas excedem o limite da classe.")
    if any(
        spell_id not in spells or not spells[spell_id]["class_spell"]
        or not 1 <= spells[spell_id]["level"] <= maximum_level
        or (sheet.character_class == "wizard" and spell_id not in sheet.spellbook)
        for spell_id in sheet.prepared_spells
    ):
        reject("Há magias preparadas indisponíveis para esta ficha.")
    arcanum_levels = []
    for spell_id in sheet.arcanum:
        spell = spells.get(spell_id)
        if (sheet.character_class != "warlock" or not spell or not spell["class_spell"]
                or not 6 <= spell["level"] <= 9
                or not specific.get(f"mystic_arcanum_level_{spell['level']}", 0)):
            reject("Há arcanos místicos indisponíveis para esta ficha.")
        arcanum_levels.append(spell["level"])
    if len(set(arcanum_levels)) != len(arcanum_levels):
        reject("Escolha apenas um arcano místico por círculo.")


def initialize_npc_sheets(cursor) -> None:
    cursor.execute(
        """
        IF COL_LENGTH(N'dbo.NpcSheets', N'Experience') IS NULL
            OR COL_LENGTH(N'dbo.NpcSheets', N'SheetData') IS NULL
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
                    Notes NVARCHAR(2000) NULL,
                    SheetData NVARCHAR(MAX) NULL
                );
            IF COL_LENGTH(N'dbo.NpcSheets', N'Experience') IS NULL
                ALTER TABLE dbo.NpcSheets ADD Experience INT NULL;
            IF COL_LENGTH(N'dbo.NpcSheets', N'SheetData') IS NULL
                ALTER TABLE dbo.NpcSheets ADD SheetData NVARCHAR(MAX) NULL;
        END;
        """
    )


def npc_sheet_metadata(sheet_data: str | None, npc_id: int) -> dict[str, object]:
    if not sheet_data:
        return {"base_type": "custom", "monster_id": None, "class_sheet": None}
    try:
        metadata = json.loads(sheet_data)
        if not isinstance(metadata, dict):
            raise ValueError("Metadados da ficha não são um objeto.")
        return metadata
    except (json.JSONDecodeError, TypeError, ValueError) as error:
        logger.exception("Metadados inválidos na ficha de NPC %s", npc_id)
        raise HTTPException(
            status_code=503, detail="Os dados desta ficha de NPC estão inválidos."
        ) from error


@app.get("/api/npcs")
def list_npc_sheets() -> dict[str, list[dict[str, object]]]:
    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT OBJECT_ID(N'dbo.NpcSheets', N'U'), "
                "COL_LENGTH(N'dbo.NpcSheets', N'Experience'), "
                "COL_LENGTH(N'dbo.NpcSheets', N'SheetData')"
            )
            table_id, experience_column, sheet_data_column = cursor.fetchone()
            if table_id is None:
                return {"results": []}
            xp_column = "Experience" if experience_column is not None else "NULL AS Experience"
            sheet_column = "SheetData" if sheet_data_column is not None else "NULL AS SheetData"
            cursor.execute(
                f"SELECT NpcId, Name, {xp_column}, {sheet_column} FROM dbo.NpcSheets ORDER BY Name, NpcId"
            )
            return {
                "results": [
                    {
                        "id": row.NpcId, "name": row.Name, "xp": row.Experience,
                        "monster_id": npc_sheet_metadata(row.SheetData, row.NpcId).get("monster_id"),
                    }
                    for row in cursor.fetchall()
                ]
            }
    except (pyodbc.Error, RuntimeError) as error:
        logger.exception("Falha ao consultar as fichas de NPC")
        raise HTTPException(
            status_code=503,
            detail="Não foi possível consultar os NPCs cadastrados.",
        ) from error


def npc_adventures_by_id(cursor) -> dict[int, dict[int, dict[str, object]]]:
    cursor.execute(
        "SELECT OBJECT_ID(N'dbo.Encounters', N'U'), OBJECT_ID(N'dbo.EncounterAdventures', N'U'), "
        "OBJECT_ID(N'dbo.Adventures', N'U')"
    )
    encounters_table, links_table, adventures_table = cursor.fetchone()
    if encounters_table is None or links_table is None or adventures_table is None:
        return {}
    cursor.execute(
        "SELECT encounters.EncounterData, adventures.AdventureId, adventures.Name "
        "FROM dbo.Encounters AS encounters "
        "JOIN dbo.EncounterAdventures AS links ON links.EncounterId = encounters.EncounterId "
        "JOIN dbo.Adventures AS adventures ON adventures.AdventureId = links.AdventureId"
    )
    result: dict[int, dict[int, dict[str, object]]] = {}
    for row in cursor.fetchall():
        try:
            data = json.loads(row.EncounterData)
            sides: dict[int, set[str]] = {}
            for item in data.get("allies", []):
                if isinstance(item.get("id"), int):
                    sides.setdefault(item["id"], set()).add("ally")
            for item in data.get("enemies", []):
                if item.get("kind") == "NPC" and isinstance(item.get("id"), int):
                    sides.setdefault(item["id"], set()).add("enemy")
        except (json.JSONDecodeError, TypeError, AttributeError):
            logger.warning("Encontro com dados inválidos ignorado na listagem de NPCs.")
            continue
        for npc_id, found in sides.items():
            entry = result.setdefault(npc_id, {}).setdefault(
                row.AdventureId, {"name": row.Name, "sides": set()}
            )
            entry["sides"] |= found
    return result


@app.get("/api/npc-catalog")
def npc_catalog() -> dict[str, list[dict[str, object]]]:
    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT OBJECT_ID(N'dbo.NpcSheets', N'U'), "
                "COL_LENGTH(N'dbo.NpcSheets', N'Experience'), "
                "COL_LENGTH(N'dbo.NpcSheets', N'SheetData')"
            )
            table_id, experience_column, sheet_data_column = cursor.fetchone()
            if table_id is None:
                return {"results": []}
            xp_column = "Experience" if experience_column is not None else "NULL AS Experience"
            sheet_column = "SheetData" if sheet_data_column is not None else "NULL AS SheetData"
            cursor.execute(
                f"SELECT NpcId, Name, ArmorClass, HitPoints, {xp_column}, {sheet_column} "
                "FROM dbo.NpcSheets ORDER BY Name, NpcId"
            )
            rows = cursor.fetchall()
            metadata = {row.NpcId: npc_sheet_metadata(row.SheetData, row.NpcId) for row in rows}
            monster_ids = sorted({
                item["monster_id"] for item in metadata.values()
                if isinstance(item.get("monster_id"), int)
            })
            monster_names: dict[int, str] = {}
            if monster_ids:
                placeholders = ", ".join("?" for _ in monster_ids)
                cursor.execute(
                    f"SELECT MonsterId, NameEnglish, NamePortuguese FROM dbo.MonsterCatalog "
                    f"WHERE MonsterId IN ({placeholders})", tuple(monster_ids),
                )
                monster_names = {
                    monster.MonsterId: monster.NamePortuguese or monster.NameEnglish
                    for monster in cursor.fetchall()
                }
            adventures = npc_adventures_by_id(cursor)
            results = []
            for row in rows:
                item = metadata[row.NpcId]
                class_sheet = item.get("class_sheet") if isinstance(item.get("class_sheet"), dict) else None
                results.append({
                    "id": row.NpcId, "name": row.Name, "xp": row.Experience,
                    "armor_class": row.ArmorClass, "hit_points": row.HitPoints,
                    "base_type": item.get("base_type") or "custom",
                    "monster_id": item.get("monster_id"),
                    "monster_name": monster_names.get(item.get("monster_id")),
                    "character_class": class_sheet.get("character_class") if class_sheet else None,
                    "class_level": class_sheet.get("level") if class_sheet else None,
                    "adventures": [
                        {"id": adventure_id, "name": entry["name"], "sides": sorted(entry["sides"])}
                        for adventure_id, entry in sorted(
                            adventures.get(row.NpcId, {}).items(),
                            key=lambda pair: (pair[1]["name"], pair[0]),
                        )
                    ],
                })
            return {"results": results}
    except (pyodbc.Error, RuntimeError) as error:
        logger.exception("Falha ao consultar o catálogo de NPCs")
        raise HTTPException(
            status_code=503,
            detail="Não foi possível consultar os NPCs cadastrados.",
        ) from error


@app.post("/api/npcs", status_code=201)
def create_npc_sheet(sheet: NpcSheetCreate) -> dict[str, int | str]:
    name = sheet.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Informe o nome do NPC.")
    if sheet.class_sheet is not None:
        validate_class_sheet(sheet.class_sheet)
    sheet_data = json.dumps({
        "base_type": sheet.base_type, "monster_id": sheet.monster_id,
        "class_sheet": sheet.class_sheet.model_dump() if sheet.class_sheet else None,
        "manual_spellcasting": sheet.manual_spellcasting.model_dump() if sheet.manual_spellcasting else None,
    })

    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            initialize_npc_sheets(cursor)
            cursor.execute(
                """
                INSERT INTO dbo.NpcSheets
                    (Name, Role, Location, ArmorClass, HitPoints, Experience, Notes, SheetData)
                OUTPUT INSERTED.NpcId
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name,
                    sheet.role.strip() or None,
                    sheet.location.strip() or None,
                    sheet.armor_class,
                    sheet.hit_points,
                    sheet.xp,
                    sheet.notes.strip() or None,
                    sheet_data,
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


@app.get("/api/npcs/{npc_id}")
def get_npc_sheet(npc_id: int) -> dict[str, object]:
    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT OBJECT_ID(N'dbo.NpcSheets', N'U'), "
                "COL_LENGTH(N'dbo.NpcSheets', N'Experience'), "
                "COL_LENGTH(N'dbo.NpcSheets', N'SheetData')"
            )
            table_id, experience_column, sheet_data_column = cursor.fetchone()
            if table_id is None:
                raise HTTPException(status_code=404, detail="Ficha de NPC não encontrada.")
            xp_column = "Experience" if experience_column is not None else "NULL AS Experience"
            sheet_column = "SheetData" if sheet_data_column is not None else "NULL AS SheetData"
            cursor.execute(
                f"SELECT NpcId, Name, Role, Location, ArmorClass, HitPoints, "
                f"{xp_column}, Notes, {sheet_column} FROM dbo.NpcSheets WHERE NpcId = ?",
                (npc_id,),
            )
            row = cursor.fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Ficha de NPC não encontrada.")
            metadata = npc_sheet_metadata(row.SheetData, npc_id)
            return {
                "id": row.NpcId, "name": row.Name, "role": row.Role or "",
                "location": row.Location or "", "armor_class": row.ArmorClass,
                "hit_points": row.HitPoints, "xp": row.Experience, "notes": row.Notes or "",
                **metadata,
            }
    except (pyodbc.Error, RuntimeError) as error:
        logger.exception("Falha ao carregar a ficha de NPC")
        raise HTTPException(status_code=503, detail="Não foi possível carregar a ficha.") from error


@app.patch("/api/npcs/{npc_id}")
def update_npc_sheet(npc_id: int, sheet: NpcSheetCreate) -> dict[str, int | str]:
    name = sheet.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Informe o nome do NPC.")
    if sheet.class_sheet is not None:
        validate_class_sheet(sheet.class_sheet)
    sheet_data = json.dumps({
        "base_type": sheet.base_type, "monster_id": sheet.monster_id,
        "class_sheet": sheet.class_sheet.model_dump() if sheet.class_sheet else None,
        "manual_spellcasting": sheet.manual_spellcasting.model_dump() if sheet.manual_spellcasting else None,
    })
    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            initialize_npc_sheets(cursor)
            cursor.execute(
                """
                UPDATE dbo.NpcSheets SET Name = ?, Role = ?, Location = ?,
                    ArmorClass = ?, HitPoints = ?, Experience = ?, Notes = ?, SheetData = ?
                WHERE NpcId = ?
                """,
                (
                    name, sheet.role.strip() or None, sheet.location.strip() or None,
                    sheet.armor_class, sheet.hit_points, sheet.xp,
                    sheet.notes.strip() or None, sheet_data, npc_id,
                ),
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Ficha de NPC não encontrada.")
            connection.commit()
    except (pyodbc.Error, RuntimeError) as error:
        logger.exception("Falha ao atualizar a ficha de NPC")
        raise HTTPException(status_code=503, detail="Não foi possível atualizar a ficha.") from error
    return {"id": npc_id, "name": name}


class EncounterAlly(BaseModel):
    key: int = Field(ge=0)
    id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=100)
    level: str = Field(max_length=100)
    used_slots: dict[str, list[list[bool]]] = Field(default_factory=dict, alias="usedSlots")


class EncounterEnemy(BaseModel):
    key: int = Field(ge=0)
    id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=100)
    kind: Literal["Monstro", "NPC"]
    xp: str = Field(max_length=100)
    quantity: str = Field(max_length=100)
    count_for_multiplier: bool = Field(alias="countForMultiplier")
    page_en: int | None = Field(default=None, alias="pageEn")
    page_pt: int | None = Field(default=None, alias="pagePt")
    used_slots: dict[str, list[list[bool]]] = Field(default_factory=dict, alias="usedSlots")


class EncounterData(BaseModel):
    player_count: str = Field(max_length=100, alias="playerCount")
    player_level: str = Field(max_length=100, alias="playerLevel")
    allies: list[EncounterAlly]
    enemies: list[EncounterEnemy]

    @model_validator(mode="after")
    def unique_keys(self):
        keys = [item.key for item in [*self.allies, *self.enemies]]
        if len(keys) != len(set(keys)):
            raise ValueError("Os participantes devem ter identificadores distintos.")
        return self


class EncounterSave(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    data: EncounterData
    adventure_id: int | None = Field(default=None, gt=0)

    @field_validator("name")
    @classmethod
    def nonempty_name(cls, name: str) -> str:
        name = name.strip()
        if not name:
            raise ValueError("Informe o nome do encontro.")
        return name


class AdventureSave(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    recommended_level: int | None = Field(default=None, ge=1, le=20)
    description: str = Field(default="", max_length=10000)

    @field_validator("name")
    @classmethod
    def nonempty_name(cls, name: str) -> str:
        name = name.strip()
        if not name:
            raise ValueError("Informe o nome da aventura.")
        return name


def initialize_adventures(cursor) -> None:
    cursor.execute(
        """
        IF OBJECT_ID(N'dbo.Adventures', N'U') IS NULL
        BEGIN
            DECLARE @lock_result INT;
            EXEC @lock_result = sys.sp_getapplock
                @Resource = N'dbo.Adventures initialization',
                @LockMode = N'Exclusive', @LockOwner = N'Transaction', @LockTimeout = 5000;
            IF @lock_result < 0
                THROW 50002, 'Could not initialize Adventures.', 1;
            IF OBJECT_ID(N'dbo.Adventures', N'U') IS NULL
                CREATE TABLE dbo.Adventures (
                    AdventureId INT IDENTITY(1,1) PRIMARY KEY,
                    Name NVARCHAR(100) NOT NULL,
                    RecommendedLevel INT NULL,
                    Description NVARCHAR(MAX) NOT NULL
                );
        END;
        """
    )


def initialize_encounter_adventures(cursor) -> None:
    initialize_adventures(cursor)
    cursor.execute(
        """
        IF OBJECT_ID(N'dbo.EncounterAdventures', N'U') IS NULL
        BEGIN
            DECLARE @lock_result INT;
            EXEC @lock_result = sys.sp_getapplock
                @Resource = N'dbo.EncounterAdventures initialization',
                @LockMode = N'Exclusive', @LockOwner = N'Transaction', @LockTimeout = 5000;
            IF @lock_result < 0
                THROW 50003, 'Could not initialize EncounterAdventures.', 1;
            IF OBJECT_ID(N'dbo.EncounterAdventures', N'U') IS NULL
                CREATE TABLE dbo.EncounterAdventures (
                    EncounterId INT NOT NULL PRIMARY KEY REFERENCES dbo.Encounters(EncounterId),
                    AdventureId INT NOT NULL REFERENCES dbo.Adventures(AdventureId)
                );
        END;
        """
    )


def set_encounter_adventure(cursor, encounter_id: int, adventure_id: int | None) -> None:
    if adventure_id is not None:
        initialize_encounter_adventures(cursor)
        cursor.execute("SELECT 1 FROM dbo.Adventures WHERE AdventureId = ?", (adventure_id,))
        if cursor.fetchone() is None:
            raise HTTPException(status_code=404, detail="Aventura não encontrada.")
    else:
        cursor.execute("SELECT OBJECT_ID(N'dbo.EncounterAdventures', N'U')")
        if cursor.fetchone()[0] is None:
            return
    cursor.execute("DELETE FROM dbo.EncounterAdventures WHERE EncounterId = ?", (encounter_id,))
    if adventure_id is not None:
        cursor.execute(
            "INSERT INTO dbo.EncounterAdventures (EncounterId, AdventureId) VALUES (?, ?)",
            (encounter_id, adventure_id),
        )


@app.get("/api/adventures")
def list_adventures() -> dict[str, list[dict[str, object]]]:
    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            cursor.execute("SELECT OBJECT_ID(N'dbo.Adventures', N'U')")
            if cursor.fetchone()[0] is None:
                return {"results": []}
            cursor.execute(
                "SELECT AdventureId, Name, RecommendedLevel, Description "
                "FROM dbo.Adventures ORDER BY Name, AdventureId"
            )
            return {"results": [
                {"id": row.AdventureId, "name": row.Name,
                 "recommended_level": row.RecommendedLevel, "description": row.Description}
                for row in cursor.fetchall()
            ]}
    except (pyodbc.Error, RuntimeError) as error:
        logger.exception("Falha ao consultar as aventuras")
        raise HTTPException(status_code=503, detail="Não foi possível consultar as aventuras.") from error


@app.get("/api/monster-type-counts")
def monster_type_counts() -> dict[str, list[dict[str, object]]]:
    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT NULLIF(LTRIM(RTRIM(CreatureType)), '') AS CreatureType, COUNT(*) AS Total "
                "FROM dbo.MonsterCatalog "
                "GROUP BY NULLIF(LTRIM(RTRIM(CreatureType)), '') "
                "ORDER BY Total DESC, CreatureType"
            )
            return {"results": [
                {"type": row.CreatureType, "count": row.Total}
                for row in cursor.fetchall()
            ]}
    except (pyodbc.Error, RuntimeError) as error:
        logger.exception("Falha ao consultar os tipos de monstros")
        raise HTTPException(status_code=503, detail="Não foi possível consultar os tipos de monstros.") from error


@app.post("/api/adventures", status_code=201)
def create_adventure(adventure: AdventureSave) -> dict[str, object]:
    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            initialize_adventures(cursor)
            cursor.execute(
                "INSERT INTO dbo.Adventures (Name, RecommendedLevel, Description) "
                "OUTPUT INSERTED.AdventureId VALUES (?, ?, ?)",
                (adventure.name, adventure.recommended_level, adventure.description),
            )
            adventure_id = cursor.fetchone()[0]
            connection.commit()
    except (pyodbc.Error, RuntimeError) as error:
        logger.exception("Falha ao cadastrar a aventura")
        raise HTTPException(status_code=503, detail="Não foi possível cadastrar a aventura.") from error
    return {"id": adventure_id, **adventure.model_dump()}


@app.patch("/api/adventures/{adventure_id}")
def update_adventure(adventure_id: int, adventure: AdventureSave) -> dict[str, object]:
    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            initialize_adventures(cursor)
            cursor.execute(
                "UPDATE dbo.Adventures SET Name = ?, RecommendedLevel = ?, Description = ? "
                "WHERE AdventureId = ?",
                (adventure.name, adventure.recommended_level, adventure.description, adventure_id),
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Aventura não encontrada.")
            connection.commit()
    except (pyodbc.Error, RuntimeError) as error:
        logger.exception("Falha ao atualizar a aventura %s", adventure_id)
        raise HTTPException(status_code=503, detail="Não foi possível atualizar a aventura.") from error
    return {"id": adventure_id, **adventure.model_dump()}


@app.delete("/api/adventures/{adventure_id}")
def delete_adventure(adventure_id: int) -> dict[str, bool]:
    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            try:
                cursor = connection.cursor()
                cursor.execute(
                    "SELECT OBJECT_ID(N'dbo.Adventures', N'U'), "
                    "OBJECT_ID(N'dbo.EncounterAdventures', N'U')"
                )
                adventures_table, links_table = cursor.fetchone()
                if adventures_table is None:
                    raise HTTPException(status_code=404, detail="Aventura não encontrada.")
                cursor.execute(
                    "SELECT AdventureId FROM dbo.Adventures WITH (UPDLOCK, HOLDLOCK) "
                    "WHERE AdventureId = ?", (adventure_id,),
                )
                if cursor.fetchone() is None:
                    raise HTTPException(status_code=404, detail="Aventura não encontrada.")
                if links_table is not None:
                    cursor.execute(
                        "DECLARE @DeletedEncounters TABLE (EncounterId INT NOT NULL); "
                        "DELETE FROM dbo.EncounterAdventures "
                        "OUTPUT DELETED.EncounterId INTO @DeletedEncounters "
                        "WHERE AdventureId = ?; "
                        "DELETE FROM dbo.Encounters "
                        "WHERE EncounterId IN (SELECT EncounterId FROM @DeletedEncounters);",
                        (adventure_id,),
                    )
                cursor.execute(
                    "DELETE FROM dbo.Adventures WHERE AdventureId = ?", (adventure_id,),
                )
                connection.commit()
            except (pyodbc.Error, HTTPException):
                connection.rollback()
                raise
    except (pyodbc.Error, RuntimeError) as error:
        logger.exception("Falha ao excluir a aventura %s", adventure_id)
        raise HTTPException(status_code=503, detail="Não foi possível excluir a aventura.") from error
    return {"deleted": True}


def initialize_encounters(cursor) -> None:
    cursor.execute(
        """
        IF OBJECT_ID(N'dbo.Encounters', N'U') IS NULL
        BEGIN
            DECLARE @lock_result INT;
            EXEC @lock_result = sys.sp_getapplock
                @Resource = N'dbo.Encounters initialization',
                @LockMode = N'Exclusive',
                @LockOwner = N'Transaction',
                @LockTimeout = 5000;
            IF @lock_result < 0
                THROW 50001, 'Could not initialize Encounters.', 1;
            IF OBJECT_ID(N'dbo.Encounters', N'U') IS NULL
                CREATE TABLE dbo.Encounters (
                    EncounterId INT IDENTITY(1,1) PRIMARY KEY,
                    Name NVARCHAR(100) NOT NULL,
                    EncounterData NVARCHAR(MAX) NOT NULL
                );
        END;
        """
    )


@app.get("/api/encounters")
def list_encounters() -> dict[str, list[dict[str, object]]]:
    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            cursor.execute("SELECT OBJECT_ID(N'dbo.Encounters', N'U'), OBJECT_ID(N'dbo.EncounterAdventures', N'U')")
            encounters_table, links_table = cursor.fetchone()
            if encounters_table is None:
                return {"results": []}
            association = "links.AdventureId" if links_table is not None else "NULL AS AdventureId"
            join = " LEFT JOIN dbo.EncounterAdventures AS links ON links.EncounterId = encounters.EncounterId" if links_table is not None else ""
            cursor.execute(
                f"SELECT encounters.EncounterId, encounters.Name, {association} "
                f"FROM dbo.Encounters AS encounters{join} ORDER BY encounters.Name, encounters.EncounterId"
            )
            return {"results": [{"id": row.EncounterId, "name": row.Name, "adventure_id": row.AdventureId} for row in cursor.fetchall()]}
    except (pyodbc.Error, RuntimeError) as error:
        logger.exception("Falha ao consultar os encontros")
        raise HTTPException(status_code=503, detail="Não foi possível consultar os encontros.") from error


@app.get("/api/encounters/{encounter_id}")
def get_encounter(encounter_id: int) -> dict[str, object]:
    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            cursor.execute("SELECT OBJECT_ID(N'dbo.Encounters', N'U'), OBJECT_ID(N'dbo.EncounterAdventures', N'U')")
            encounters_table, links_table = cursor.fetchone()
            if encounters_table is None:
                raise HTTPException(status_code=404, detail="Encontro não encontrado.")
            association = "links.AdventureId" if links_table is not None else "NULL AS AdventureId"
            join = " LEFT JOIN dbo.EncounterAdventures AS links ON links.EncounterId = encounters.EncounterId" if links_table is not None else ""
            cursor.execute(
                f"SELECT encounters.Name, encounters.EncounterData, {association} "
                f"FROM dbo.Encounters AS encounters{join} WHERE encounters.EncounterId = ?",
                (encounter_id,),
            )
            row = cursor.fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Encontro não encontrado.")
            try:
                data = EncounterData.model_validate_json(row.EncounterData)
            except ValueError as error:
                logger.exception("Dados inválidos no encontro %s", encounter_id)
                raise HTTPException(status_code=503, detail="Os dados deste encontro estão inválidos.") from error
            return {"id": encounter_id, "name": row.Name, "adventure_id": row.AdventureId, "data": data.model_dump(by_alias=True)}
    except (pyodbc.Error, RuntimeError) as error:
        logger.exception("Falha ao carregar o encontro %s", encounter_id)
        raise HTTPException(status_code=503, detail="Não foi possível carregar o encontro.") from error


def _encounter_save_error(error: Exception, action: str) -> HTTPException:
    detail = f"Não foi possível {action} o encontro."
    if isinstance(error, pyodbc.Error) and "(229)" in str(error):
        detail = (
            "O usuário do banco não tem as permissões necessárias para salvar "
            "encontros ou associá-los a aventuras. Consulte a configuração do banco."
        )
    return HTTPException(status_code=503, detail=detail)


@app.post("/api/encounters", status_code=201)
def create_encounter(encounter: EncounterSave) -> dict[str, int | str | None]:
    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            initialize_encounters(cursor)
            cursor.execute(
                "INSERT INTO dbo.Encounters (Name, EncounterData) OUTPUT INSERTED.EncounterId VALUES (?, ?)",
                (encounter.name, encounter.data.model_dump_json(by_alias=True)),
            )
            encounter_id = cursor.fetchone()[0]
            if encounter.adventure_id is not None:
                set_encounter_adventure(cursor, encounter_id, encounter.adventure_id)
            connection.commit()
    except (pyodbc.Error, RuntimeError) as error:
        logger.exception("Falha ao salvar o encontro")
        raise _encounter_save_error(error, "salvar") from error
    return {"id": encounter_id, "name": encounter.name, "adventure_id": encounter.adventure_id}


@app.patch("/api/encounters/{encounter_id}")
def update_encounter(encounter_id: int, encounter: EncounterSave) -> dict[str, int | str | None]:
    try:
        with pyodbc.connect(get_connection_string(), timeout=5) as connection:
            cursor = connection.cursor()
            initialize_encounters(cursor)
            cursor.execute(
                "UPDATE dbo.Encounters SET Name = ?, EncounterData = ? WHERE EncounterId = ?",
                (encounter.name, encounter.data.model_dump_json(by_alias=True), encounter_id),
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Encontro não encontrado.")
            if "adventure_id" in encounter.model_fields_set:
                set_encounter_adventure(cursor, encounter_id, encounter.adventure_id)
            connection.commit()
    except (pyodbc.Error, RuntimeError) as error:
        logger.exception("Falha ao atualizar o encontro %s", encounter_id)
        raise _encounter_save_error(error, "atualizar") from error
    return {"id": encounter_id, "name": encounter.name, "adventure_id": encounter.adventure_id}


FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"

if (FRONTEND_DIST / "index.html").is_file():
    # Serve o frontend compilado; deve ficar depois de todas as rotas /api.
    @app.get("/{path:path}", include_in_schema=False)
    def serve_frontend(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Recurso não encontrado.")
        target = (FRONTEND_DIST / path).resolve()
        if target.is_file() and FRONTEND_DIST in target.parents:
            return FileResponse(target)
        return FileResponse(FRONTEND_DIST / "index.html")
