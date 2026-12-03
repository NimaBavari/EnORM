import unittest

from EnORM import CASCADE, Column, Float, ForeignKey, Integer, Model, Serial, String
from EnORM.exceptions import FieldNotExist, OrphanColumn
from EnORM.query import Subquery

from .defs import Human, Pet, reset_model_state


class ModelFixture(unittest.TestCase):
    model_cls: type[Pet]
    foreign_mapped: type[Human]
    model_instance: Pet
    person: Human

    @classmethod
    def setUpClass(cls) -> None:
        cls.model_cls = Pet
        cls.foreign_mapped = Human
        cls.model_instance = cls.model_cls(name="Sakura", age=5, owner_id=Serial(21))  # type: ignore[arg-type]
        cls.person = cls.foreign_mapped(
            id=Serial(21),  # type: ignore[arg-type]
            full_name="Nima Bavari Goudarzi",
            age=32,
        )

    def setUp(self) -> None:
        reset_model_state(Human, Pet)
        self.addCleanup(reset_model_state, Human, Pet)


class TestModel(ModelFixture):
    def test_model_type(self) -> None:
        self.assertIsInstance(self.model_instance, Model)
        self.assertIsInstance(self.model_instance, self.model_cls)

    def test_model_fields(self) -> None:
        self.assertDictEqual(
            self.model_cls.get_fields(),
            {"name": self.model_cls.name, "age": self.model_cls.age, "owner_id": self.model_cls.owner_id},
        )
        self.assertEqual(self.model_cls.name.type, String)
        self.assertEqual(self.model_cls.age.type, Integer)

    def test_model_table_name(self) -> None:
        self.assertEqual(self.model_cls.get_table_name(), "pets")

    def test_model_primary_key(self) -> None:
        self.assertIsNone(self.model_cls.get_primary_key_column())

    def test_model_connector_key(self) -> None:
        self.assertEqual(self.model_cls.get_connector_column(self.foreign_mapped), self.model_cls.owner_id)
        self.assertIsNone(self.foreign_mapped.get_connector_column(self.model_cls))

    def test_model_existing_compound_attr(self) -> None:
        self.assertIsInstance(self.person.pets, Subquery)
        self.assertEqual(
            self.person.pets.inner_sql,
            "SELECT pets.* FROM pets JOIN humans ON pets.owner_id = humans.id WHERE pets.owner_id = %s"
            % self.person.id,
        )

    def test_model_nonexisting_compound_attr(self) -> None:
        with self.assertRaises(FieldNotExist):
            _ = self.person.tots

    def test_model_label(self) -> None:
        table_as = self.foreign_mapped.label("h")
        self.assertIsInstance(table_as, type)
        self.assertEqual(table_as, self.foreign_mapped)
        self.assertEqual(table_as.alias, "h")


class TestColumn(ModelFixture):
    def test_column_state_outside_model_context(self) -> None:
        c = Column(Float)
        with self.assertRaises(OrphanColumn):
            _ = c.model

    def test_column_attr_vals_with_model_context(self) -> None:
        self.assertEqual(self.model_instance.name, "Sakura")
        self.assertEqual(self.model_instance.age, 5)

        self.assertEqual(self.model_cls.name.model, Pet)
        self.assertEqual(self.model_cls.name.variable_name, "name")
        self.assertEqual(self.model_cls.name.view_name, "pets")

        self.assertEqual(self.model_cls.age.model, Pet)
        self.assertEqual(self.model_cls.age.variable_name, "age")
        self.assertEqual(self.model_cls.age.view_name, "pets")

        self.assertEqual(self.model_cls.owner_id.model, Pet)
        self.assertEqual(self.model_cls.owner_id.variable_name, "owner_id")
        self.assertEqual(self.model_cls.owner_id.view_name, "pets")

    def test_column_attr_types_with_model_context(self) -> None:
        self.assertEqual(self.model_cls.name.type, String)
        self.assertEqual(self.model_cls.age.type, Integer)

    def test_column_label(self) -> None:
        column_as = self.model_cls.age.label("pet_age")
        self.assertIsInstance(column_as, Column)
        self.assertEqual(column_as, self.model_cls.age)
        self.assertEqual(column_as.alias, "pet_age")


class TestForeignKey(ModelFixture):
    def test_foreign_key(self) -> None:
        rel = self.model_cls.owner_id.rel
        assert rel is not None
        self.assertIsInstance(rel, ForeignKey)
        self.assertIs(rel.foreign_model, self.foreign_mapped)
        self.assertEqual(rel.reverse_name, "pets")
        self.assertEqual(rel.on_delete, CASCADE)
