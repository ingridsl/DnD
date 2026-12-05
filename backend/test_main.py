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
