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


if __name__ == "__main__":
    unittest.main()
