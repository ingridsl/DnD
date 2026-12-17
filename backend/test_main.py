import json
import unittest
from unittest.mock import MagicMock, patch

import pyodbc
from fastapi import HTTPException
from pydantic import ValidationError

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


class MonsterTypeCountTests(unittest.TestCase):
    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_counts_catalog_types_including_untyped_monsters(self, connect, _connection_string):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.fetchall.return_value = [
            MagicMock(CreatureType="Beast", Total=4),
            MagicMock(CreatureType=None, Total=2),
        ]
        self.assertEqual(main.monster_type_counts(), {"results": [
            {"type": "Beast", "count": 4}, {"type": None, "count": 2},
        ]})
        query = cursor.execute.call_args.args[0]
        self.assertIn("GROUP BY NULLIF(LTRIM(RTRIM(CreatureType)), '')", query)
        self.assertIn("COUNT(*)", query)

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect", side_effect=pyodbc.Error("connection failed"))
    def test_database_failure_is_reported(self, _connect, _connection_string):
        with self.assertRaises(HTTPException) as raised:
            main.monster_type_counts()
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
                "level_int": 2,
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
        self.assertEqual(result["results"][0]["id"], "acid-arrow")
        self.assertEqual(result["results"][0]["level_number"], 2)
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
    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_updates_both_names_and_normalizes_optional_portuguese(self, connect, _connection_string):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.rowcount = 1
        main.update_monster(7, main.MonsterUpdate(name_en=" Dragon ", name_pt="  "))
        self.assertEqual(cursor.execute.call_args.args, (
            "UPDATE dbo.MonsterCatalog SET NameEnglish = ?, NamePortuguese = ? WHERE MonsterId = ?",
            ["Dragon", None, 7],
        ))

    def test_rejects_empty_or_null_english_name(self):
        for value in ("  ", None):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                main.MonsterUpdate(name_en=value)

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


class MonsterCreationAndHomebrewTests(unittest.TestCase):
    def list_catalog(self, **kwargs):
        return main.list_monsters(
            q="", creature_type="", cr_min=None, cr_max=None, xp_min=None, xp_max=None,
            page=1, page_size=50, sort_by="name_en", sort_direction="asc", **kwargs,
        )

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_creation_persists_both_homebrew_choices(self, connect, _connection_string):
        connection = connect.return_value.__enter__.return_value
        cursor = connection.cursor.return_value
        cursor.fetchone.return_value = (42,)
        for homebrew in (False, True):
            with self.subTest(homebrew=homebrew):
                result = main.create_monster(main.MonsterCreate(
                    name_en=" Creature ", name_pt=" Criatura ", homebrew=homebrew,
                ))
                self.assertEqual(result, {"id": 42})
                query, params = cursor.execute.call_args.args
                self.assertIn("IsHomebrew", query)
                self.assertEqual(params[0], "Manual")
                self.assertEqual(params[3:], ("Creature", "Criatura", homebrew))
        self.assertEqual(connection.commit.call_count, 2)

    def test_creation_rejects_whitespace_name(self):
        with self.assertRaises(ValidationError):
            main.MonsterCreate(name_en="   ")

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_filter_and_result_include_homebrew(self, connect, _connection_string):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.fetchone.side_effect = [(1,), (1,)]
        cursor.fetchall.return_value = [MagicMock(
            MonsterId=1, NameEnglish="Creature", NamePortuguese=None, CreatureType=None,
            ChallengeRating=None, Experience=None, PageEnglish=None, PagePortuguese=None,
            SourceKey="Manual", IsHomebrew=True,
        )]
        result = self.list_catalog(homebrew_only=True)
        self.assertTrue(result["results"][0]["homebrew"])
        self.assertIn("WHERE IsHomebrew = 1", cursor.execute.call_args_list[1].args[0])
        self.assertIn("WHERE IsHomebrew = 1", cursor.execute.call_args_list[2].args[0])

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_old_catalog_without_column_remains_readable_and_filter_is_empty(self, connect, _connection_string):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.fetchone.side_effect = [(None,), (0,)]
        cursor.fetchall.return_value = []
        result = self.list_catalog(homebrew_only=True)
        self.assertEqual(result["total"], 0)
        self.assertIn("WHERE 1 = 0", cursor.execute.call_args_list[1].args[0])
        self.assertIn("CAST(0 AS BIT) AS IsHomebrew", cursor.execute.call_args_list[2].args[0])


class MonsterDeletionTests(unittest.TestCase):
    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_deletes_homebrew_with_atomic_condition(self, connect, _connection_string):
        connection = connect.return_value.__enter__.return_value
        cursor = connection.cursor.return_value
        cursor.fetchone.return_value = (1,)
        cursor.rowcount = 1
        self.assertEqual(main.delete_monster(7), {"id": 7, "deleted": True})
        self.assertEqual(cursor.execute.call_args.args, (
            "DELETE FROM dbo.MonsterCatalog WHERE MonsterId = ? AND IsHomebrew = 1", (7,),
        ))
        connection.commit.assert_called_once()

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_rejects_non_homebrew_and_missing_monsters(self, connect, _connection_string):
        connection = connect.return_value.__enter__.return_value
        cursor = connection.cursor.return_value
        cursor.rowcount = 0
        for result, status in (((1,), 403), (None, 404)):
            with self.subTest(status=status):
                cursor.fetchone.side_effect = [(1,), result]
                with self.assertRaises(HTTPException) as raised:
                    main.delete_monster(7)
                self.assertEqual(raised.exception.status_code, status)
        connection.commit.assert_not_called()

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_old_catalog_without_homebrew_column_cannot_delete_existing_monster(self, connect, _connection_string):
        connection = connect.return_value.__enter__.return_value
        cursor = connection.cursor.return_value
        cursor.fetchone.side_effect = [(None,), (1,)]
        with self.assertRaises(HTTPException) as raised:
            main.delete_monster(7)
        self.assertEqual(raised.exception.status_code, 403)
        self.assertFalse(any("DELETE" in call.args[0] for call in cursor.execute.call_args_list))
        connection.commit.assert_not_called()


class NpcListingTests(unittest.TestCase):
    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_lists_npcs_with_xp_and_preserves_missing_values(self, connect, _connection_string):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.fetchone.return_value = (1, 4, 4)
        cursor.fetchall.return_value = [
            MagicMock(NpcId=1, Name="Aliado", Experience=None, SheetData=None),
            MagicMock(NpcId=2, Name="Inimigo", Experience=0, SheetData='{"base_type":"monster","monster_id":42}'),
        ]
        self.assertEqual(main.list_npc_sheets(), {"results": [
            {"id": 1, "name": "Aliado", "xp": None, "monster_id": None},
            {"id": 2, "name": "Inimigo", "xp": 0, "monster_id": 42},
        ]})

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_catalog_includes_stats_base_and_adventures(self, connect, _connection_string):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.fetchone.side_effect = [(1, 4, 4), (1, 1, 1)]
        cursor.fetchall.side_effect = [
            [MagicMock(NpcId=1, Name="Aliado", ArmorClass=12, HitPoints=9, Experience=None, SheetData=None),
             MagicMock(NpcId=2, Name="Inimigo", ArmorClass=None, HitPoints=30, Experience=5,
                       SheetData='{"base_type":"monster","monster_id":42}')],
            [MagicMock(MonsterId=42, NameEnglish="Ogre", NamePortuguese=None)],
            [MagicMock(EncounterData='{"allies":[{"id":1}],"enemies":[{"id":2,"kind":"NPC"},{"id":1,"kind":"Monstro"}]}',
                       AdventureId=7, Name="Mina"),
             MagicMock(EncounterData="{", AdventureId=8, Name="Inválida")],
        ]
        results = main.npc_catalog()["results"]
        self.assertEqual(results[0]["adventures"], [{"id": 7, "name": "Mina", "sides": ["ally"]}])
        self.assertEqual((results[0]["armor_class"], results[0]["hit_points"]), (12, 9))
        self.assertEqual(results[1]["monster_name"], "Ogre")
        self.assertEqual(results[1]["adventures"], [{"id": 7, "name": "Mina", "sides": ["enemy"]}])

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_empty_database_has_no_npcs(self, connect, _connection_string):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.fetchone.return_value = (None, None, None)
        self.assertEqual(main.list_npc_sheets(), {"results": []})
        self.assertEqual(cursor.execute.call_count, 1)

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_old_table_without_xp_returns_null_without_migration(self, connect, _connection_string):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.fetchone.return_value = (1, None, None)
        cursor.fetchall.return_value = [MagicMock(NpcId=3, Name="Antigo", Experience=None, SheetData=None)]
        self.assertEqual(main.list_npc_sheets()["results"][0]["xp"], None)
        self.assertIn("NULL AS Experience", cursor.execute.call_args.args[0])
        self.assertIn("NULL AS SheetData", cursor.execute.call_args.args[0])

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_invalid_npc_metadata_is_reported(self, connect, _connection_string):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.fetchone.return_value = (1, 1, 1)
        cursor.fetchall.return_value = [MagicMock(NpcId=3, Name="Inválido", Experience=1, SheetData="{")]
        with self.assertRaises(HTTPException) as raised:
            main.list_npc_sheets()
        self.assertEqual(raised.exception.status_code, 503)

    @patch.object(main, "get_connection_string", side_effect=RuntimeError("configuração ausente"))
    def test_database_error_is_reported(self, _connection_string):
        with self.assertRaises(HTTPException) as raised:
            main.list_npc_sheets()
        self.assertEqual(raised.exception.status_code, 503)


class NpcEditingTests(unittest.TestCase):
    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_loads_old_sheet_without_experience_column(self, connect, _connection_string):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.fetchone.side_effect = [
            (1, None, None),
            MagicMock(
                NpcId=3, Name="Antigo", Role=None, Location="Torre",
                ArmorClass=12, HitPoints=9, Experience=None, Notes=None, SheetData=None,
            ),
        ]
        result = main.get_npc_sheet(3)
        self.assertEqual(result, {
            "id": 3, "name": "Antigo", "role": "", "location": "Torre",
            "armor_class": 12, "hit_points": 9, "xp": None, "notes": "",
            "base_type": "custom", "monster_id": None, "class_sheet": None,
        })
        self.assertIn("NULL AS Experience", cursor.execute.call_args.args[0])

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_loading_missing_sheet_returns_404(self, connect, _connection_string):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.fetchone.side_effect = [(1, 1, None), None]
        with self.assertRaises(HTTPException) as raised:
            main.get_npc_sheet(999)
        self.assertEqual(raised.exception.status_code, 404)

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_updates_existing_sheet_including_zero_xp(self, connect, _connection_string):
        connection = connect.return_value.__enter__.return_value
        cursor = connection.cursor.return_value
        cursor.rowcount = 1
        result = main.update_npc_sheet(
            3, main.NpcSheetCreate(name=" Novo ", role=" Guarda ", xp=0)
        )
        self.assertEqual(result, {"id": 3, "name": "Novo"})
        params = cursor.execute.call_args.args[1]
        self.assertEqual(params[:7], ("Novo", "Guarda", None, None, None, 0, None))
        self.assertEqual(json.loads(params[7]), {
            "base_type": "custom", "monster_id": None, "class_sheet": None,
            "manual_spellcasting": None,
        })
        self.assertEqual(params[8], 3)
        connection.commit.assert_called_once()

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_updating_missing_sheet_returns_404_without_commit(self, connect, _connection_string):
        connection = connect.return_value.__enter__.return_value
        connection.cursor.return_value.rowcount = 0
        with self.assertRaises(HTTPException) as raised:
            main.update_npc_sheet(999, main.NpcSheetCreate(name="Novo"))
        self.assertEqual(raised.exception.status_code, 404)
        connection.commit.assert_not_called()


class NpcClassTests(unittest.TestCase):
    def rules(self, character_class, level, spells, casting=None, specific=None):
        return {
            "class": character_class, "level": level, "spells": spells,
            "spellcasting": casting or {}, "class_specific": specific or {},
        }

    @patch.object(main, "validate_class_sheet")
    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_saves_and_loads_class_race(self, connect, _connection_string, _validate):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.fetchone.return_value = (7,)
        sheet = main.NpcSheetCreate(
            name="NPC", base_type="class",
            class_sheet=main.NpcClassSheet(character_class="wizard", level=1, race="Meio-elfo"),
        )
        main.create_npc_sheet(sheet)
        metadata = cursor.execute.call_args.args[1][-1]
        self.assertEqual(json.loads(metadata)["class_sheet"]["race"], "Meio-elfo")
        cursor.fetchone.side_effect = [
            (1, 1, 1),
            MagicMock(
                NpcId=7, Name="NPC", Role=None, Location=None, ArmorClass=None,
                HitPoints=None, Experience=None, Notes=None, SheetData=metadata,
            ),
        ]
        self.assertEqual(main.get_npc_sheet(7)["class_sheet"]["race"], "Meio-elfo")

    def test_old_class_sheet_without_race_is_still_valid(self):
        sheet = main.NpcClassSheet.model_validate({"character_class": "wizard", "level": 1})
        self.assertEqual(sheet.race, "")

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_monster_manual_spellcasting_round_trip(self, connect, _connection_string):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.fetchone.return_value = (7,)
        manual = {
            "spells": [{"id": "acid-splash", "name": "Acid Splash", "level": 0}],
            "slots_maximum": [2] + [0] * 8,
            "slots_remaining": [1] + [0] * 8,
        }
        main.create_npc_sheet(main.NpcSheetCreate(
            name="NPC", base_type="monster", monster_id=4, manual_spellcasting=manual,
        ))
        metadata = cursor.execute.call_args.args[1][-1]
        cursor.fetchone.side_effect = [
            (1, 1, 1),
            MagicMock(
                NpcId=7, Name="NPC", Role=None, Location=None, ArmorClass=None,
                HitPoints=None, Experience=None, Notes=None, SheetData=metadata,
            ),
        ]
        result = main.get_npc_sheet(7)
        self.assertEqual(result["monster_id"], 4)
        self.assertEqual(result["manual_spellcasting"], manual)

    def test_manual_spellcasting_rejects_bad_slots_duplicates_and_nonmonster_base(self):
        manual = {
            "spells": [{"id": "light", "name": "Light", "level": 0}],
            "slots_maximum": [1] + [0] * 8,
            "slots_remaining": [2] + [0] * 8,
        }
        with self.assertRaises(ValidationError):
            main.NpcSheetCreate(name="NPC", base_type="monster", monster_id=1, manual_spellcasting=manual)
        manual["slots_remaining"][0] = 1
        manual["spells"].append(manual["spells"][0])
        with self.assertRaises(ValidationError):
            main.NpcSheetCreate(name="NPC", base_type="monster", monster_id=1, manual_spellcasting=manual)
        manual["spells"].pop()
        with self.assertRaises(ValidationError):
            main.NpcSheetCreate(name="NPC", base_type="custom", manual_spellcasting=manual)

    @patch.object(main, "_get_external_json")
    def test_non_casting_class_does_not_fetch_spell_catalog(self, get_external_json):
        get_external_json.return_value = {"level": 1, "class_specific": {}}
        result = main.get_class_level("fighter", 1)
        self.assertEqual(result["spells"], [])
        get_external_json.assert_called_once()

    @patch.object(main, "_get_external_json")
    def test_incomplete_class_spell_catalog_reports_error(self, get_external_json):
        get_external_json.side_effect = [
            {"level": 1, "class_specific": {}, "spellcasting": {"spell_slots_level_1": 2}},
            {"count": 2, "results": [{"index": "shield", "name": "Shield", "level": 1}]},
        ]
        with self.assertRaises(HTTPException) as raised:
            main.get_class_level("wizard", 1)
        self.assertEqual(raised.exception.status_code, 502)

    @patch.object(main, "get_class_level")
    def test_wizard_requires_prepared_spells_to_be_in_spellbook(self, get_rules):
        get_rules.return_value = self.rules("wizard", 1, [
            {"id": "shield", "name": "Shield", "level": 1, "class_spell": True},
            {"id": "light", "name": "Light", "level": 0, "class_spell": True},
        ], {"cantrips_known": 3, "spell_slots_level_1": 2})
        valid = main.NpcClassSheet(
            character_class="wizard", level=1, ability_score=16,
            cantrips=["light"], spellbook=["shield"], prepared_spells=["shield"],
            slots_remaining=[1, 0, 0, 0, 0, 0, 0, 0, 0],
        )
        main.validate_class_sheet(valid)
        with self.assertRaises(HTTPException):
            main.validate_class_sheet(valid.model_copy(update={"spellbook": []}))
        with self.assertRaises(HTTPException):
            main.validate_class_sheet(valid.model_copy(update={"slots_remaining": [3] + [0] * 8}))

    @patch.object(main, "get_class_level")
    def test_warlock_pact_slots_and_mystic_arcanum(self, get_rules):
        get_rules.return_value = self.rules("warlock", 11, [
            {"id": "hex", "name": "Hex", "level": 1, "class_spell": True},
            {"id": "circle-of-death", "name": "Circle of Death", "level": 6, "class_spell": True},
            {"id": "eyebite", "name": "Eyebite", "level": 6, "class_spell": True},
        ], {"spell_slots_level_5": 3, "spells_known": 11},
            {"mystic_arcanum_level_6": 1})
        valid = main.NpcClassSheet(
            character_class="warlock", level=11, known_spells=["hex"],
            arcanum=["circle-of-death"], slots_remaining=[0, 0, 0, 0, 2, 0, 0, 0, 0],
        )
        main.validate_class_sheet(valid)
        with self.assertRaises(HTTPException):
            main.validate_class_sheet(valid.model_copy(update={"arcanum": ["circle-of-death", "eyebite"]}))
        with self.assertRaises(HTTPException):
            main.validate_class_sheet(valid.model_copy(update={"known_spells": ["circle-of-death"]}))

    @patch.object(main, "get_class_level")
    def test_bard_foreign_spells_obey_magical_secrets_limit(self, get_rules):
        get_rules.return_value = self.rules("bard", 10, [
            {"id": "shield", "name": "Shield", "level": 1, "class_spell": False},
            {"id": "light", "name": "Light", "level": 0, "class_spell": False},
            {"id": "fireball", "name": "Fireball", "level": 3, "class_spell": False},
        ], {"spell_slots_level_5": 2, "spells_known": 14}, {"magical_secrets_max_5": 2})
        valid = main.NpcClassSheet(character_class="bard", level=10, known_spells=["shield", "light"])
        main.validate_class_sheet(valid)
        with self.assertRaises(HTTPException):
            main.validate_class_sheet(valid.model_copy(update={"known_spells": ["shield", "light", "fireball"]}))

    @patch.object(main, "get_class_level")
    def test_bard_can_choose_a_bard_cantrip_as_a_magical_secret(self, get_rules):
        get_rules.return_value = self.rules("bard", 10, [
            {"id": "light", "name": "Light", "level": 0, "class_spell": True},
        ], {"cantrips_known": 4, "spells_known": 14, "spell_slots_level_5": 2},
            {"magical_secrets_max_5": 2})
        sheet = main.NpcClassSheet(character_class="bard", level=10, known_spells=["light"])
        main.validate_class_sheet(sheet)
        with self.assertRaises(HTTPException):
            main.validate_class_sheet(sheet.model_copy(update={"cantrips": ["light"]}))

    @patch.object(main, "get_class_level")
    def test_prepared_limit_uses_paladin_half_level_and_ability_modifier(self, get_rules):
        get_rules.return_value = self.rules("paladin", 2, [
            {"id": "bless", "name": "Bless", "level": 1, "class_spell": True},
            {"id": "aid", "name": "Aid", "level": 2, "class_spell": True},
        ], {"spell_slots_level_1": 2})
        sheet = main.NpcClassSheet(character_class="paladin", level=2, ability_score=8, prepared_spells=["bless"])
        main.validate_class_sheet(sheet)
        with self.assertRaises(HTTPException):
            main.validate_class_sheet(sheet.model_copy(update={"prepared_spells": ["aid"]}))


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


class EncounterTests(unittest.TestCase):
    def encounter(self):
        return main.EncounterSave.model_validate({
            "name": "  Emboscada  ",
            "data": {
                "playerCount": "4", "playerLevel": "3",
                "allies": [{
                    "key": 0, "id": 8, "name": "Maga", "level": "3",
                    "usedSlots": {"default": [[False, True]], "1": [[True, True]]},
                }],
                "enemies": [{
                    "key": 1, "id": 4, "name": "Ogro", "kind": "Monstro",
                    "xp": "450", "quantity": "2", "countForMultiplier": False,
                    "pagePt": 237,
                }],
            },
        })

    def test_accepts_encounter_with_multiple_monsters_and_optional_pages(self):
        encounter = main.EncounterSave.model_validate({
            "name": "Durnn",
            "data": {
                "playerCount": "5", "playerLevel": "3", "allies": [],
                "enemies": [
                    {"key": 0, "name": "Hobgoblin", "kind": "Monstro", "id": 166,
                     "pageEn": None, "pagePt": None, "xp": "100", "quantity": "3",
                     "countForMultiplier": True, "usedSlots": {}},
                    {"key": 1, "name": "Goblin", "kind": "Monstro", "id": 147,
                     "pageEn": 166, "pagePt": 173, "xp": "50", "quantity": "2",
                     "countForMultiplier": True, "usedSlots": {}},
                ],
            },
            "adventure_id": 1,
        })
        self.assertEqual(len(encounter.data.enemies), 2)
        self.assertIsNone(encounter.data.enemies[0].page_en)
        self.assertEqual(encounter.adventure_id, 1)

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_save_reports_database_permission_denial(self, connect, _connection_string):
        connection = connect.return_value.__enter__.return_value
        connection.cursor.return_value.execute.side_effect = pyodbc.ProgrammingError(
            "42000", "permission denied (229)",
        )
        with self.assertRaises(HTTPException) as raised:
            main.create_encounter(self.encounter())
        self.assertEqual(raised.exception.status_code, 503)
        self.assertIn("permissões", raised.exception.detail)
        connection.commit.assert_not_called()

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_create_and_load_preserve_participants_and_spell_slots(self, connect, _connection_string):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        connect.return_value.__enter__.return_value = connection
        cursor.fetchone.return_value = (17,)
        encounter = self.encounter()

        self.assertEqual(main.create_encounter(encounter), {
            "id": 17, "name": "Emboscada", "adventure_id": None,
        })
        encoded = cursor.execute.call_args.args[1][1]
        self.assertEqual(json.loads(encoded)["allies"][0]["usedSlots"]["1"], [[True, True]])
        self.assertFalse(json.loads(encoded)["enemies"][0]["countForMultiplier"])
        connection.commit.assert_called_once()

        cursor.fetchone.side_effect = [
            (1, None), MagicMock(Name="Emboscada", EncounterData=encoded, AdventureId=None),
        ]
        result = main.get_encounter(17)
        self.assertEqual(result["data"], encounter.data.model_dump(by_alias=True))

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_update_missing_encounter_reports_not_found(self, connect, _connection_string):
        connection = MagicMock()
        connect.return_value.__enter__.return_value = connection
        connection.cursor.return_value.rowcount = 0
        with self.assertRaises(HTTPException) as raised:
            main.update_encounter(42, self.encounter())
        self.assertEqual(raised.exception.status_code, 404)
        connection.commit.assert_not_called()

    def test_rejects_duplicate_participant_keys_and_blank_name(self):
        data = self.encounter().model_dump(by_alias=True)
        data["data"]["enemies"][0]["key"] = 0
        with self.assertRaises(ValueError):
            main.EncounterSave.model_validate(data)
        data["data"]["enemies"][0]["key"] = 1
        data["name"] = "   "
        with self.assertRaises(ValueError):
            main.EncounterSave.model_validate(data)

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_move_or_remove_existing_encounter_adventure(self, connect, _connection_string):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.rowcount = 1
        encounter = self.encounter().model_copy(update={"adventure_id": 5})
        cursor.fetchone.return_value = (1,)
        result = main.update_encounter(17, encounter)
        self.assertEqual(result["adventure_id"], 5)
        self.assertEqual(cursor.execute.call_args.args, (
            "INSERT INTO dbo.EncounterAdventures (EncounterId, AdventureId) VALUES (?, ?)", (17, 5),
        ))
        cursor.reset_mock()
        encounter = encounter.model_copy(update={"adventure_id": None})
        main.update_encounter(17, encounter)
        self.assertEqual(cursor.execute.call_args.args, (
            "DELETE FROM dbo.EncounterAdventures WHERE EncounterId = ?", (17,),
        ))

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_invalid_adventure_does_not_commit_encounter(self, connect, _connection_string):
        connection = connect.return_value.__enter__.return_value
        cursor = connection.cursor.return_value
        cursor.fetchone.side_effect = [(17,), None]
        with self.assertRaises(HTTPException) as raised:
            main.create_encounter(self.encounter().model_copy(update={"adventure_id": 99}))
        self.assertEqual(raised.exception.status_code, 404)
        connection.commit.assert_not_called()

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_autosave_without_adventure_field_preserves_association(self, connect, _connection_string):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.rowcount = 1
        main.update_encounter(17, self.encounter())
        self.assertEqual(cursor.execute.call_count, 2)
        self.assertIn("UPDATE dbo.Encounters", cursor.execute.call_args.args[0])

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_list_reads_existing_encounters_without_link_table(self, connect, _connection_string):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.fetchone.return_value = (1, None)
        cursor.fetchall.return_value = [MagicMock(EncounterId=3, Name="Antigo", AdventureId=None)]
        self.assertEqual(main.list_encounters(), {"results": [
            {"id": 3, "name": "Antigo", "adventure_id": None},
        ]})
        self.assertIn("NULL AS AdventureId", cursor.execute.call_args.args[0])

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_list_and_load_return_saved_adventure(self, connect, _connection_string):
        cursor = connect.return_value.__enter__.return_value.cursor.return_value
        cursor.fetchone.return_value = (1, 1)
        cursor.fetchall.return_value = [MagicMock(EncounterId=3, Name="Torre", AdventureId=5)]
        self.assertEqual(main.list_encounters()["results"][0]["adventure_id"], 5)
        self.assertIn("LEFT JOIN dbo.EncounterAdventures", cursor.execute.call_args.args[0])
        cursor.fetchone.side_effect = [
            (1, 1),
            MagicMock(Name="Torre", AdventureId=5, EncounterData=self.encounter().data.model_dump_json(by_alias=True)),
        ]
        self.assertEqual(main.get_encounter(3)["adventure_id"], 5)


class AdventureTests(unittest.TestCase):
    def test_requires_only_nonblank_name_and_valid_optional_level(self):
        adventure = main.AdventureSave(name=" Jornada ")
        self.assertEqual(adventure.model_dump(), {
            "name": "Jornada", "recommended_level": None, "description": "",
        })
        for values in ({"name": "  "}, {"name": "A", "recommended_level": 0},
                       {"name": "A", "recommended_level": 21}):
            with self.subTest(values=values), self.assertRaises(ValidationError):
                main.AdventureSave(**values)

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_create_and_update_adventure(self, connect, _connection_string):
        connection = connect.return_value.__enter__.return_value
        cursor = connection.cursor.return_value
        cursor.fetchone.return_value = (9,)
        cursor.rowcount = 1
        adventure = main.AdventureSave(name="Viagem", recommended_level=3, description="A torre")
        created = main.create_adventure(adventure)
        self.assertEqual(created, {"id": 9, **adventure.model_dump()})
        self.assertEqual(cursor.execute.call_args.args[1], ("Viagem", 3, "A torre"))
        self.assertEqual(main.update_adventure(9, adventure), created)
        self.assertEqual(cursor.execute.call_args.args[1], ("Viagem", 3, "A torre", 9))
        self.assertEqual(connection.commit.call_count, 2)

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_update_missing_adventure_returns_404(self, connect, _connection_string):
        connection = connect.return_value.__enter__.return_value
        connection.cursor.return_value.rowcount = 0
        with self.assertRaises(HTTPException) as raised:
            main.update_adventure(99, main.AdventureSave(name="Perdida"))
        self.assertEqual(raised.exception.status_code, 404)
        connection.commit.assert_not_called()

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_delete_adventure_and_associated_encounters_in_transaction(self, connect, _connection_string):
        connection = connect.return_value.__enter__.return_value
        cursor = connection.cursor.return_value
        cursor.fetchone.side_effect = [(1, 1), (9,)]
        self.assertEqual(main.delete_adventure(9), {"deleted": True})
        calls = cursor.execute.call_args_list
        self.assertIn("UPDLOCK, HOLDLOCK", calls[1].args[0])
        self.assertIn("DELETE FROM dbo.EncounterAdventures", calls[2].args[0])
        self.assertIn("OUTPUT DELETED.EncounterId", calls[2].args[0])
        self.assertIn("DELETE FROM dbo.Encounters", calls[2].args[0])
        self.assertEqual(calls[2].args[1], (9,))
        self.assertEqual(calls[3].args, ("DELETE FROM dbo.Adventures WHERE AdventureId = ?", (9,)))
        connection.commit.assert_called_once()

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_delete_adventure_without_link_table(self, connect, _connection_string):
        connection = connect.return_value.__enter__.return_value
        cursor = connection.cursor.return_value
        cursor.fetchone.side_effect = [(1, None), (9,)]
        self.assertEqual(main.delete_adventure(9), {"deleted": True})
        self.assertEqual(cursor.execute.call_count, 3)
        connection.commit.assert_called_once()

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_delete_missing_adventure_rolls_back(self, connect, _connection_string):
        connection = connect.return_value.__enter__.return_value
        cursor = connection.cursor.return_value
        cursor.fetchone.side_effect = [(1, 1), None]
        with self.assertRaises(HTTPException) as raised:
            main.delete_adventure(99)
        self.assertEqual(raised.exception.status_code, 404)
        connection.rollback.assert_called_once()
        connection.commit.assert_not_called()

    @patch.object(main, "get_connection_string", return_value="connection")
    @patch.object(main.pyodbc, "connect")
    def test_delete_encounter_failure_rolls_back_adventure(self, connect, _connection_string):
        connection = connect.return_value.__enter__.return_value
        cursor = connection.cursor.return_value
        cursor.fetchone.side_effect = [(1, 1), (9,)]
        cursor.execute.side_effect = [None, None, pyodbc.Error("delete failed")]
        with self.assertRaises(HTTPException) as raised:
            main.delete_adventure(9)
        self.assertEqual(raised.exception.status_code, 503)
        connection.rollback.assert_called_once()
        connection.commit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
