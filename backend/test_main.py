import unittest
from unittest.mock import MagicMock, patch

import pyodbc
from fastapi import HTTPException

import main


class StatusEndpointTests(unittest.TestCase):
    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_returns_hello_when_database_query_succeeds(self, connect, _connection_string):
        connection = MagicMock()
        connect.return_value.__enter__.return_value = connection

        result = main.get_status()

        self.assertEqual(result, {"message": "Olá, mestre!", "database": "connected"})
        connect.assert_called_once_with("connection", timeout=3)
        connection.execute.assert_called_once_with("SELECT 1")

    @patch.object(main, "get_connection_string", side_effect=RuntimeError("configuração ausente"))
    def test_returns_service_unavailable_when_configuration_is_missing(self, _connection_string):
        with self.assertRaises(HTTPException) as raised:
            main.get_status()

        self.assertEqual(raised.exception.status_code, 503)

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect", side_effect=pyodbc.Error("connection failed"))
    def test_returns_service_unavailable_when_database_connection_fails(
        self, _connect, _connection_string
    ):
        with self.assertRaises(HTTPException) as raised:
            main.get_status()

        self.assertEqual(raised.exception.status_code, 503)


class ExternalCatalogTests(unittest.TestCase):
    @patch.object(main, "_get_external_json")
    def test_lists_open5e_spells_with_external_detail_links(self, get_external_json):
        get_external_json.return_value = {
            "count": 1,
            "results": [{
                "slug": "acid-arrow",
                "name": "Acid Arrow",
                "level": "2nd-level",
                "school": "Evocation",
                "range": "90 feet",
                "casting_time": "1 action",
                "duration": "Instantaneous",
                "components": "V, S, M",
                "dnd_class": "Druid, Wizard",
            }],
        }

        result = main.list_spells()

        self.assertEqual(result["total"], 1)
        self.assertEqual(result["results"][0]["name"], "Acid Arrow")
        self.assertEqual(
            result["results"][0]["url"],
            "https://open5e.com/spells/srd_acid-arrow",
        )

    @patch.object(main, "_get_external_json")
    def test_weapon_catalog_excludes_magic_items_and_returns_stats(self, get_external_json):
        def external_json(url):
            if url.endswith("/equipment-categories/weapon"):
                return {
                    "equipment": [
                        {"name": "Longsword", "url": "/api/2014/equipment/longsword"},
                        {"name": "Magic Sword", "url": "/api/2014/magic-items/sword"},
                    ],
                }
            return {
                "name": "Longsword",
                "category_range": "Martial Melee",
                "weapon_range": "Melee",
                "damage": {
                    "damage_dice": "1d8",
                    "damage_type": {"name": "Slashing"},
                },
                "cost": {"quantity": 15, "unit": "gp"},
                "weight": 3,
                "properties": [{"name": "Versatile"}],
                "url": "/api/2014/equipment/longsword",
            }

        get_external_json.side_effect = external_json

        result = main.list_equipment("weapons")

        self.assertEqual(result["total"], 1)
        self.assertEqual(result["results"][0]["damage"], "1d8 Slashing")
        self.assertEqual(result["results"][0]["attack_ability"], "FOR")
        self.assertEqual(result["results"][0]["url"], (
            "https://www.dnd5eapi.co/api/2014/equipment/longsword"
        ))

    @patch.object(main, "_get_external_json")
    def test_weapon_attack_ability_accounts_for_ranged_and_finesse_weapons(
        self, get_external_json
    ):
        weapons = [
            {"name": "Dagger", "url": "/api/2014/equipment/dagger"},
            {"name": "Longbow", "url": "/api/2014/equipment/longbow"},
        ]

        def external_json(url):
            if url.endswith("/equipment-categories/weapon"):
                return {"equipment": weapons}
            if url.endswith("/dagger"):
                return {
                    "name": "Dagger",
                    "weapon_range": "Melee",
                    "properties": [{"name": "Finesse"}, {"name": "Thrown"}],
                    "url": "/api/2014/equipment/dagger",
                }
            return {
                "name": "Longbow",
                "weapon_range": "Ranged",
                "properties": [],
                "url": "/api/2014/equipment/longbow",
            }

        get_external_json.side_effect = external_json

        result = main.list_equipment("weapons")
        abilities = {item["name"]: item["attack_ability"] for item in result["results"]}

        self.assertEqual(abilities, {"Dagger": "FOR ou DES", "Longbow": "DES"})

    @patch.object(main, "_get_external_json", side_effect=RuntimeError("offline"))
    def test_external_catalog_errors_are_reported_as_bad_gateway(self, _get_external_json):
        with self.assertRaises(HTTPException) as raised:
            main.list_equipment("shields")

        self.assertEqual(raised.exception.status_code, 502)


class MonsterUpdateTests(unittest.TestCase):
    @patch.object(main.pyodbc, "connect")
    def test_updates_only_the_submitted_fields(self, connect):
        connection = MagicMock()
        cursor = MagicMock()
        connect.return_value.__enter__.return_value = connection
        connection.cursor.return_value = cursor
        cursor.rowcount = 1

        result = main.update_monster(
            7,
            main.MonsterUpdate(cr=2, page_pt=18),
        )

        self.assertEqual(result, {"id": 7, "updated": True})
        cursor.execute.assert_called_once_with(
            "UPDATE dbo.MonsterCatalog SET ChallengeRating = ?, PagePortuguese = ? WHERE MonsterId = ?",
            [2.0, 18, 7],
        )
        connection.commit.assert_called_once()

    def test_rejects_empty_update(self):
        with self.assertRaises(HTTPException) as raised:
            main.update_monster(7, main.MonsterUpdate())

        self.assertEqual(raised.exception.status_code, 400)

    @patch.object(main.pyodbc, "connect")
    def test_rejects_type_that_is_not_registered(self, connect):
        connection = MagicMock()
        cursor = MagicMock()
        connect.return_value.__enter__.return_value = connection
        connection.cursor.return_value = cursor
        cursor.fetchone.return_value = None

        with self.assertRaises(HTTPException) as raised:
            main.update_monster(7, main.MonsterUpdate.model_validate({"type": "Unlisted"}))

        self.assertEqual(raised.exception.status_code, 400)
        self.assertEqual(cursor.execute.call_count, 2)


class NpcListingTests(unittest.TestCase):
    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_lists_npcs_with_xp_and_preserves_missing_values(self, connect, _connection_string):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.fetchone.return_value = (1, 4)
        cursor.fetchall.return_value = [
            MagicMock(NpcId=1, Name="Aliado", Experience=None),
            MagicMock(NpcId=2, Name="Inimigo", Experience=0),
        ]
        self.assertEqual(main.list_npc_sheets(), {"results": [
            {"id": 1, "name": "Aliado", "xp": None},
            {"id": 2, "name": "Inimigo", "xp": 0},
        ]})

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_empty_database_has_no_npcs(self, connect, _connection_string):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.fetchone.return_value = (None, None)
        self.assertEqual(main.list_npc_sheets(), {"results": []})
        self.assertEqual(cursor.execute.call_count, 1)

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_old_table_without_xp_returns_null_without_migration(self, connect, _connection_string):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.fetchone.return_value = (1, None)
        cursor.fetchall.return_value = [MagicMock(NpcId=3, Name="Antigo", Experience=None)]
        self.assertEqual(main.list_npc_sheets()["results"][0]["xp"], None)
        self.assertIn("NULL AS Experience", cursor.execute.call_args.args[0])

    @patch.object(main, "get_connection_string", side_effect=RuntimeError("configuração ausente"))
    def test_database_error_is_reported(self, _connection_string):
        with self.assertRaises(HTTPException) as raised:
            main.list_npc_sheets()
        self.assertEqual(raised.exception.status_code, 503)


class MonsterTypeTests(unittest.TestCase):
    @patch.object(main.pyodbc, "connect")
    def test_adds_new_monster_type(self, connect):
        connection = MagicMock()
        cursor = MagicMock()
        connect.return_value.__enter__.return_value = connection
        connection.cursor.return_value = cursor
        cursor.fetchone.return_value = None

        result = main.create_monster_type(main.MonsterTypeCreate(name=" Fey "))

        self.assertEqual(result, {"name": "Fey"})
        self.assertEqual(
            cursor.execute.call_args_list[-1].args,
            ("INSERT INTO dbo.MonsterTypes (TypeName) VALUES (?)", ("Fey",)),
        )
        connection.commit.assert_called_once()

    def test_rejects_blank_monster_type(self):
        with self.assertRaises(HTTPException) as raised:
            main.create_monster_type(main.MonsterTypeCreate(name="   "))

        self.assertEqual(raised.exception.status_code, 400)


class MonsterSortingTests(unittest.TestCase):
    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_orders_by_selected_column_and_direction(self, connect, _connection_string):
        connection = MagicMock()
        cursor = MagicMock()
        connect.return_value.__enter__.return_value = connection
        connection.cursor.return_value = cursor
        cursor.fetchone.return_value = (1,)
        cursor.fetchall.return_value = []

        main.list_monsters(
            q="",
            creature_type="",
            cr_min=None,
            cr_max=None,
            xp_min=None,
            xp_max=None,
            page=1,
            page_size=50,
            sort_by="xp",
            sort_direction="desc",
        )

        query = cursor.execute.call_args_list[-1].args[0]
        self.assertIn(
            "ORDER BY CASE WHEN Experience IS NULL THEN 1 ELSE 0 END ASC, "
            "Experience DESC, NameEnglish ASC, MonsterId ASC",
            query,
        )

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_name_sort_does_not_repeat_the_name_column(self, connect, _connection_string):
        connection = MagicMock()
        cursor = MagicMock()
        connect.return_value.__enter__.return_value = connection
        connection.cursor.return_value = cursor
        cursor.fetchone.return_value = (1,)
        cursor.fetchall.return_value = []

        main.list_monsters(
            q="",
            creature_type="",
            cr_min=None,
            cr_max=None,
            xp_min=None,
            xp_max=None,
            page=1,
            page_size=50,
            sort_by="name_en",
            sort_direction="asc",
        )

        query = cursor.execute.call_args_list[-1].args[0]
        self.assertIn("NameEnglish ASC, MonsterId ASC", query)
        self.assertNotIn("NameEnglish ASC, NameEnglish ASC", query)


if __name__ == "__main__":
    unittest.main()
