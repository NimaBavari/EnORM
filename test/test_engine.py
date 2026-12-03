import unittest

from .defs import MYSQL_CONN_STR, ORACLE_CONN_STR, POSTGRESQL_CONN_STR, SQL_SERVER_CONN_STR, SQLITE_CONN_STR, FakeEngine


class TestEngine(unittest.TestCase):
    def test_postgresql_conn_str(self) -> None:
        self.assertEqual(FakeEngine(POSTGRESQL_CONN_STR).dialect, "postgresql")

    def test_mysql_conn_str(self) -> None:
        self.assertEqual(FakeEngine(MYSQL_CONN_STR).dialect, "mysql")

    def test_sqlite_conn_str(self) -> None:
        self.assertEqual(FakeEngine(SQLITE_CONN_STR).dialect, "sqlite")

    def test_sql_server_conn_str(self) -> None:
        self.assertEqual(FakeEngine(SQL_SERVER_CONN_STR).dialect, "sql_server")

    def test_oracle_conn_str(self) -> None:
        self.assertEqual(FakeEngine(ORACLE_CONN_STR).dialect, "oracle")

    def test_no_dialect_conn_str(self) -> None:
        self.assertEqual(FakeEngine("yeeee://haaaaa").dialect, "yeeee")

    def test_no_schema_conn_str(self) -> None:
        with self.assertRaisesRegex(ValueError, "missing a scheme"):
            _ = FakeEngine("djksjjkjdskdjdj")
