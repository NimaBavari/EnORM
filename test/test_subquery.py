import unittest

from EnORM.column import VirtualField
from EnORM.exceptions import EntityError
from EnORM.query import Query, Subquery

from .defs import Human, reset_model_state


class TestSubquery(unittest.TestCase):
    sq: Subquery

    @classmethod
    def setUpClass(cls) -> None:
        reset_model_state(Human)
        cls.sq = Query(Human, Human.full_name, Human.age).filter(Human.age >= 30).subquery()

    @classmethod
    def tearDownClass(cls) -> None:
        reset_model_state(Human)

    def test_subquery_type(self) -> None:
        self.assertIsInstance(self.sq, Subquery)

    def test_subquery_existing_fields(self) -> None:
        virtual_fld = self.sq.full_name
        self.assertIsInstance(virtual_fld, VirtualField)
        self.assertEqual(virtual_fld.variable_name, "full_name")
        self.assertEqual(virtual_fld.view_name, self.sq.view_name)

    def test_subquery_nonexisting_fields(self) -> None:
        with self.assertRaisesRegex(EntityError, "Wrong field for subquery"):
            _ = self.sq.id

    def test_subquery_sql(self) -> None:
        self.assertEqual(self.sq.inner_sql, "SELECT humans.full_name, humans.age FROM humans WHERE humans.age >= 30")
        self.assertEqual(
            self.sq.full_sql,
            "(SELECT humans.full_name, humans.age FROM humans WHERE humans.age >= 30) AS %s" % self.sq.view_name,
        )
