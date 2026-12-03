import unittest
from typing import List, Tuple

from EnORM.custom_types import BaseFieldRef
from EnORM.db_engine import AbstractEngine
from EnORM.exceptions import EntityError, FieldNotExist, MethodChainingError
from EnORM.functions import count
from EnORM.query import Query, QuerySet, Record, Subquery

from .defs import POSTGRESQL_CONN_STR, FakeEngine, Human, Pet, reset_model_state


class TestQuery(unittest.TestCase):
    def setUp(self) -> None:
        reset_model_state(Human, Pet)
        self.addCleanup(reset_model_state, Human, Pet)
        self.addCleanup(setattr, AbstractEngine, "active_instance", None)

    def _activate_engine(self) -> FakeEngine:
        engine = FakeEngine(POSTGRESQL_CONN_STR)
        setattr(AbstractEngine, "active_instance", engine)
        return engine

    def _first(self, query: Query) -> Record:
        result = query.first()
        self.assertIsNotNone(result)
        assert result is not None
        return result

    def test_query_init(self) -> None:
        q = Query(Human, Human.id, Human.full_name)
        self.assertSequenceEqual(q.entities, (Human, Human.id, Human.full_name))
        self.assertEqual(str(q), "SELECT humans.id, humans.full_name FROM humans")

    def test_query_join_model_without_connector(self) -> None:
        with self.assertRaisesRegex(EntityError, "No connector key found"):
            _ = Query(Human, Human.id, Human.full_name).join(Pet)

    def test_query_join_model_with_connector_without_exprs(self) -> None:
        q = Query(Pet, Pet.age).join(Human)
        self.assertEqual(str(q), "SELECT pets.age FROM pets JOIN humans ON pets.owner_id = humans.id")

    def test_query_join_model_with_connector_with_exprs(self) -> None:
        q = Query(Pet, Pet.age).join(Human, Human.id == Pet.owner_id)
        self.assertEqual(str(q), "SELECT pets.age FROM pets JOIN humans ON humans.id = pets.owner_id")

    def test_query_join_subquery_without_exprs(self) -> None:
        sq = Query(Human, Human.id, Human.full_name).subquery()
        with self.assertRaisesRegex(EntityError, "Cannot join subquery without connector expressions"):
            _ = Query(Pet, Pet.name, Pet.age).join(sq)

    def test_query_join_subquery_with_exprs(self) -> None:
        sq = Query(Human, Human.id, Human.full_name).subquery()
        q = Query(Pet, Pet.name, Pet.age).join(sq, sq.full_name == Pet.name)
        self.assertEqual(
            str(q),
            "SELECT pets.name, pets.age FROM pets JOIN (SELECT humans.id, humans.full_name FROM humans) AS %s ON "
            "%s.full_name = pets.name" % (sq.view_name, sq.view_name),
        )

    def test_query_filter(self) -> None:
        q = Query(Human, Human.full_name).filter(Human.age == 44, Human.id > 15)
        self.assertEqual(str(q), "SELECT humans.full_name FROM humans WHERE humans.age = 44 AND humans.id > 15")

    def test_query_filter_by(self) -> None:
        q = Query(Human, Human.full_name).filter_by(age=24, gender="M")
        self.assertEqual(str(q), "SELECT humans.full_name FROM humans WHERE humans.age = 24 AND humans.gender = M")

    def test_query_filter_implicit_equijoin(self) -> None:
        q = Query(Pet, Pet.name).filter(Pet.owner_id == Human.id)
        self.assertEqual(str(q), "SELECT pets.name FROM pets, humans WHERE pets.owner_id = humans.id")

    def test_query_filter_implicit_equijoin_with_where(self) -> None:
        q = Query(Pet, Pet.name).filter(Pet.owner_id == Human.id, Human.age > 30)
        self.assertEqual(
            str(q),
            "SELECT pets.name FROM pets, humans WHERE pets.owner_id = humans.id AND humans.age > 30",
        )

    def test_query_filter_implicit_equijoin_after_where(self) -> None:
        q = Query(Pet, Pet.name).filter(Human.age > 30, Pet.owner_id == Human.id)
        self.assertEqual(
            str(q),
            "SELECT pets.name FROM pets, humans WHERE humans.age > 30 AND pets.owner_id = humans.id",
        )

    def test_query_filter_implicit_equijoin_selects_joined_model(self) -> None:
        q = Query(Pet, Pet.name, Human.full_name).filter(Pet.owner_id == Human.id)
        self.assertEqual(
            str(q),
            "SELECT pets.name, humans.full_name FROM pets, humans WHERE pets.owner_id = humans.id",
        )

    def test_query_filter_same_table_equality_does_not_add_table(self) -> None:
        q = Query(Human, Human.full_name).filter(Human.id == Human.age)
        self.assertEqual(str(q), "SELECT humans.full_name FROM humans WHERE humans.id = humans.age")

    def test_query_filter_after_explicit_join_does_not_add_implicit_table(self) -> None:
        q = Query(Pet, Pet.name).join(Human, Pet.owner_id == Human.id).filter(Pet.owner_id == Human.id)
        self.assertEqual(
            str(q),
            "SELECT pets.name FROM pets JOIN humans ON pets.owner_id = humans.id " "WHERE pets.owner_id = humans.id",
        )

    def test_query_join_model_and_select_joined_column(self) -> None:
        q = Query(Pet, Pet.name, Human.full_name).join(Human, Pet.owner_id == Human.id)
        self.assertEqual(
            str(q),
            "SELECT pets.name, humans.full_name FROM pets JOIN humans ON pets.owner_id = humans.id",
        )

    def test_query_group_by(self) -> None:
        q = Query(Human, Human.id, Human.full_name).group_by(Human.age)
        self.assertEqual(str(q), "SELECT humans.id, humans.full_name FROM humans GROUP BY humans.age")

    def test_query_group_by_agg(self) -> None:
        groups: List[Tuple[BaseFieldRef, str]] = [("age_count", "age_count"), (Human.age, "humans.age")]
        for group_by, group_by_sql in groups:
            with self.subTest(group_by=group_by):
                q = Query(Human, Human.id, count(Human.age).label("age_count")).group_by(group_by)
                self.assertEqual(
                    str(q),
                    "SELECT humans.id, COUNT(humans.age) AS age_count FROM humans GROUP BY %s" % group_by_sql,
                )

    def test_query_having(self) -> None:
        q = Query(Human, Human.id, count(Human.age).label("age_count")).having(count(Human.age) > 5)
        self.assertEqual(str(q), "SELECT humans.id, COUNT(humans.age) AS age_count FROM humans HAVING humans.age > 5")

    def test_query_order_by_labelless(self) -> None:
        q = Query(Human, Human.id, Human.full_name).order_by(Human.age)
        self.assertEqual(str(q), "SELECT humans.id, humans.full_name FROM humans ORDER BY humans.age")

    def test_query_order_by_labeled(self) -> None:
        q = Query(Human, Human.id, Human.full_name.label("fname")).order_by("fname")
        self.assertEqual(str(q), "SELECT humans.id, humans.full_name AS fname FROM humans ORDER BY fname")

    def test_query_limit(self) -> None:
        q = Query(Human, Human.id, Human.full_name).limit(20)
        self.assertEqual(str(q), "SELECT humans.id, humans.full_name FROM humans LIMIT 20")

    def test_query_offset(self) -> None:
        q = Query(Human, Human.id, Human.full_name).offset(10)
        self.assertEqual(str(q), "SELECT humans.id, humans.full_name FROM humans OFFSET 10")

    def test_query_slice(self) -> None:
        q = Query(Human, Human.id, Human.full_name).slice(12, 16)
        self.assertEqual(str(q), "SELECT humans.id, humans.full_name FROM humans LIMIT 4 OFFSET 12")

    def test_query_desc(self) -> None:
        with self.assertRaisesRegex(MethodChainingError, "Cannot use `desc` without `order_by`"):
            _ = Query(Human, Human.id, Human.full_name).desc()

        q = Query(Human, Human.id, Human.full_name).order_by(Human.age).desc()
        self.assertEqual(str(q), "SELECT humans.id, humans.full_name FROM humans ORDER BY humans.age DESC")

    def test_query_distinct(self) -> None:
        q = Query(Human, Human.id, Human.full_name).distinct()
        self.assertEqual(str(q), "SELECT DISTINCT humans.id, humans.full_name FROM humans")

    def test_query_subquery(self) -> None:
        q = Query(Human, Human.id, Human.full_name).filter(Human.age == 30)
        sq = q.subquery()
        self.assertIsInstance(sq, Subquery)
        self.assertEqual(str(sq), str(q))
        self.assertListEqual(sq.column_names, ["*", "id", "full_name"])

    def test_query_update_direct(self) -> None:
        q = Query(Human, Human.id, Human.full_name).filter(Human.age == 30)
        q.update(age=20)
        self.assertEqual(str(q), "UPDATE humans SET humans.age = 20 WHERE humans.age = 30")

    def test_query_update_indirect(self) -> None:
        self._activate_engine()
        q = Query(Human, Human.id, Human.full_name).filter(Human.age == 30)
        result = self._first(q)
        result.age += 1
        self.assertEqual(
            str(q),
            "UPDATE humans SET humans.age = 31 WHERE humans.age = 30 AND humans.id = 17 AND "
            "humans.full_name = Jacques Trate AND humans.age = 30",
        )

    def test_query_delete(self) -> None:
        q = Query(Human, Human.id, Human.full_name).filter(Human.age == 30)
        q.delete()
        self.assertEqual(str(q), "DELETE FROM humans WHERE humans.age = 30")

    def test_query_execs(self) -> None:
        self._activate_engine()
        q = Query(Human, Human.id, Human.full_name).filter(Human.age == 30)
        self.assertEqual(q.count(), 2)
        self.assertTrue(q.exists())

    def test_query_record_identity(self) -> None:
        self._activate_engine()
        q = Query(Human, Human.id, Human.full_name, Human.age).filter(Human.age == 30)
        res = self._first(q)
        self.assertIsInstance(res, Record)
        self.assertDictEqual(res.dct, {"id": 17, "full_name": "Jacques Trate", "age": 30})
        self.assertEqual(res.query, q)

    def test_query_record_nonexistent_attr(self) -> None:
        self._activate_engine()
        res = self._first(Query(Human, Human.id, Human.full_name).filter(Human.age == 30))
        with self.assertRaises(FieldNotExist):
            _ = res.phone_number

    def test_query_record_existent_attr(self) -> None:
        self._activate_engine()
        res = self._first(Query(Human, Human.id, Human.full_name, Human.age).filter(Human.age == 30))
        self.assertEqual(res.age, 30)

    def test_query_record_reverse_name_row(self) -> None:
        self._activate_engine()
        res = self._first(Query(Human).filter(Human.age == 30))
        self.assertEqual(
            res.pets.inner_sql,
            "SELECT pets.* FROM pets JOIN humans ON pets.owner_id = humans.id WHERE pets.owner_id = 17",
        )

    def test_query_record_reverse_name_not_row(self) -> None:
        self._activate_engine()
        res = self._first(Query(Human, Human.id, Human.full_name).filter(Human.age == 30))
        with self.assertRaises(FieldNotExist):
            _ = res.pets

    def test_query_queryset(self) -> None:
        self._activate_engine()
        q = Query(Human, Human.id, Human.full_name, Human.age).filter(Human.age == 30)
        res = q.all()
        self.assertIsInstance(res, QuerySet)
        self.assertEqual(len(res), 2)
        self.assertIsInstance(res[1], Record)

        slc = res[1:]  # type: ignore[index]
        self.assertIsInstance(slc, list)
        self.assertEqual(len(slc), 1)
        member = slc[0]  # type: ignore[index]
        self.assertIsInstance(member, Record)
        self.assertDictEqual(member.dct, {"id": 34, "full_name": "Joanna Males", "age": 30})
        self.assertEqual(member.query, q)
