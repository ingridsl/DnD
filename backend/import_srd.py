import argparse
import json
import shutil
import subprocess
from decimal import Decimal

import pyodbc

from main import get_connection_string


OPEN5E_URL = (
    "https://api.open5e.com/v1/monsters/"
    "?document__slug=wotc-srd"
    "&fields=slug,name,type,cr,armor_class,hit_points"
    "&limit=1000"
)
SOURCE_KEY = "SRD 5.1"
SOURCE_URL = "https://api.open5e.com/v1/monsters/?document__slug=wotc-srd"
XP_BY_CR = {
    Decimal("0"): 10,
    Decimal("0.125"): 25,
    Decimal("0.25"): 50,
    Decimal("0.5"): 100,
    Decimal("1"): 200,
    Decimal("2"): 450,
    Decimal("3"): 700,
    Decimal("4"): 1100,
    Decimal("5"): 1800,
    Decimal("6"): 2300,
    Decimal("7"): 2900,
    Decimal("8"): 3900,
    Decimal("9"): 5000,
    Decimal("10"): 5900,
    Decimal("11"): 7200,
    Decimal("12"): 8400,
    Decimal("13"): 10000,
    Decimal("14"): 11500,
    Decimal("15"): 13000,
    Decimal("16"): 15000,
    Decimal("17"): 18000,
    Decimal("18"): 20000,
    Decimal("19"): 22000,
    Decimal("20"): 25000,
    Decimal("21"): 33000,
    Decimal("22"): 41000,
    Decimal("23"): 50000,
    Decimal("24"): 62000,
    Decimal("25"): 75000,
    Decimal("26"): 90000,
    Decimal("27"): 105000,
    Decimal("28"): 120000,
    Decimal("29"): 135000,
    Decimal("30"): 155000,
}


def fetch_monsters() -> list[dict[str, object]]:
    curl = shutil.which("curl.exe") or shutil.which("curl")
    if not curl:
        raise RuntimeError("Instale o curl para importar dados da API Open5e.")

    response = subprocess.run(
        [curl, "--fail", "--silent", "--show-error", "--max-time", "30", OPEN5E_URL],
        capture_output=True,
        check=True,
        text=True,
    )
    payload = json.loads(response.stdout)

    results = payload.get("results")
    if not isinstance(results, list) or not results:
        raise RuntimeError("A fonte Open5e não retornou monstros do SRD 5.1.")
    if len(results) != payload.get("count"):
        raise RuntimeError("A lista recebida da Open5e está incompleta.")
    return results


def import_monsters(combat_only: bool = False) -> int:
    monsters = fetch_monsters()
    with pyodbc.connect(get_connection_string(), timeout=10) as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            IF OBJECT_ID(N'dbo.MonsterCatalog', N'U') IS NULL
            BEGIN
                CREATE TABLE dbo.MonsterCatalog (
                    MonsterId INT IDENTITY(1,1) PRIMARY KEY,
                    SourceKey NVARCHAR(40) NOT NULL,
                    SourceSlug NVARCHAR(160) NOT NULL,
                    NameEnglish NVARCHAR(200) NOT NULL,
                    NamePortuguese NVARCHAR(200) NULL,
                    IsHomebrew BIT NOT NULL CONSTRAINT DF_MonsterCatalog_IsHomebrew DEFAULT 0,
                    CreatureType NVARCHAR(100) NULL,
                    ChallengeRating DECIMAL(6,3) NULL,
                    Experience INT NULL,
                    PageEnglish SMALLINT NULL,
                    PagePortuguese SMALLINT NULL,
                    SourceUrl NVARCHAR(500) NOT NULL,
                    CONSTRAINT UQ_MonsterCatalog_SourceSlug
                        UNIQUE (SourceKey, SourceSlug)
                );
                CREATE INDEX IX_MonsterCatalog_NameEnglish
                    ON dbo.MonsterCatalog (NameEnglish);
                CREATE INDEX IX_MonsterCatalog_CreatureType
                    ON dbo.MonsterCatalog (CreatureType);
            END
            """
        )

        cursor.execute(
            """
            IF COL_LENGTH(N'dbo.MonsterCatalog', N'ArmorClass') IS NULL
                ALTER TABLE dbo.MonsterCatalog ADD ArmorClass INT NULL;
            IF COL_LENGTH(N'dbo.MonsterCatalog', N'HitPoints') IS NULL
                ALTER TABLE dbo.MonsterCatalog ADD HitPoints INT NULL;
            """
        )

        updated = 0
        for monster in monsters:
            armor_class = monster["armor_class"]
            hit_points = monster["hit_points"]
            if combat_only:
                cursor.execute(
                    """
                    UPDATE dbo.MonsterCatalog SET ArmorClass = ?, HitPoints = ?
                    WHERE SourceKey = ? AND SourceSlug = ?
                    """,
                    (armor_class, hit_points, SOURCE_KEY, monster["slug"]),
                )
                updated += cursor.rowcount
                continue

            challenge_rating = Decimal(str(monster["cr"]))
            experience = XP_BY_CR.get(challenge_rating)
            if experience is None:
                raise ValueError(
                    f"ND não mapeado para XP no SRD 5.1: {challenge_rating}"
                )

            values = (
                monster["name"],
                monster["type"],
                challenge_rating,
                experience,
                SOURCE_URL,
                armor_class,
                hit_points,
                SOURCE_KEY,
                monster["slug"],
            )
            cursor.execute(
                """
                UPDATE dbo.MonsterCatalog
                SET NameEnglish = ?, CreatureType = ?, ChallengeRating = ?,
                    Experience = ?, SourceUrl = ?, ArmorClass = ?, HitPoints = ?
                WHERE SourceKey = ? AND SourceSlug = ?
                """,
                values,
            )
            if cursor.rowcount == 0:
                cursor.execute(
                    """
                    INSERT INTO dbo.MonsterCatalog (
                        SourceKey, SourceSlug, NameEnglish, CreatureType,
                        ChallengeRating, Experience, SourceUrl, ArmorClass, HitPoints
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        SOURCE_KEY,
                        monster["slug"],
                        monster["name"],
                        monster["type"],
                        challenge_rating,
                        experience,
                        SOURCE_URL,
                        armor_class,
                        hit_points,
                    ),
                )

        connection.commit()
    return updated if combat_only else len(monsters)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--combat-only", action="store_true")
    args = parser.parse_args()
    print(f"{import_monsters(combat_only=args.combat_only)} monstros do SRD 5.1 importados/atualizados.")
