import pytest
from django.core.exceptions import ImproperlyConfigured
from django.db import IntegrityError, models, transaction
from django.utils.module_loading import import_string

from django_typed_fields import CompoundField, SubfieldsExceedingError, SubfieldsMissingError
from django_typed_fields.compound import AutoPackChecker, CompoundDescriptor
from tests.testapp.fields import Person, PersonField
from tests.testapp.models import (
    ChildRecord,
    CustomRecord,
    DerivedRecord,
    OtherDerivedRecord,
    Record,
    RequiredRecord,
)


@pytest.fixture
def subfields_match():
    return [
        CompoundField.subfield_factory("fname", models.CharField(max_length=20)),
        CompoundField.subfield_factory("age", models.IntegerField()),
    ]


@pytest.fixture
def subfields_exceeding(subfields_match):
    return [*subfields_match, CompoundField.subfield_factory("bday", models.IntegerField())]


@pytest.fixture
def subfields_missing(subfields_match):
    return subfields_match[:1]


class TestAutoPackChecker:
    @pytest.mark.parametrize(
        ("fixture", "expected"),
        [
            ("subfields_match", (set(), set())),
            ("subfields_missing", (set(), {"age"})),
            ("subfields_exceeding", ({"bday"}, set())),
        ],
    )
    def test_alignment(self, request, fixture, expected):
        checker = AutoPackChecker(Person, request.getfixturevalue(fixture))
        assert checker.match() == expected
        assert bool(checker) == (expected == (set(), set()))


class TestCompoundField:
    def test_raises_when_subfields_exceeding(self, subfields_exceeding):
        with pytest.raises(SubfieldsExceedingError) as caught:
            CompoundField(klass=Person, subfields=subfields_exceeding)
        assert isinstance(caught.value, ImproperlyConfigured)

    def test_raises_when_subfields_missing(self, subfields_missing):
        with pytest.raises(SubfieldsMissingError) as caught:
            CompoundField(klass=Person, subfields=subfields_missing)
        assert isinstance(caught.value, ImproperlyConfigured)

    def test_custom_pack_skips_alignment(self, subfields_exceeding, subfields_missing):
        class CustomPackField(CompoundField):
            def repack(self, model_instance):
                return model_instance.payload

            def unpack(self, obj):
                return {"payload": obj}

        assert CustomPackField(klass=Person, subfields=subfields_exceeding)
        assert CustomPackField(klass=Person, subfields=subfields_missing)

    @pytest.mark.parametrize("method", ["repack", "unpack"])
    def test_one_default_pack_method_still_requires_alignment(self, method, subfields_missing):
        field_class = type("PartialCustomField", (CompoundField,), {method: lambda self, value: value})
        with pytest.raises(SubfieldsMissingError):
            field_class(klass=Person, subfields=subfields_missing)

    def test_descriptor_is_available_on_class(self):
        assert isinstance(Record.person, CompoundDescriptor)
        assert Record.person.field is Record._meta.get_field("person")

    def test_deconstruct_preserves_nondefault_options(self):
        field = Record._meta.get_field("person")
        name, path, args, kwargs = field.deconstruct()
        rebuilt = import_string(path)(*args, **kwargs)
        assert name == "person"
        assert rebuilt.max_length == 73
        assert rebuilt.null and rebuilt.blank
        assert rebuilt.verbose_name == "Primary person"
        assert rebuilt.subfields[0].instance.max_length == 73
        assert all(component.instance.null for component in rebuilt.subfields)
        assert rebuilt.subfields[0] is not field.subfields[0]
        assert rebuilt.subfields[0].instance is not field.subfields[0].instance

    def test_values_are_detached_and_components_remain_current(self):
        record = Record(person=Person("Ada", 36))
        detached = record.person
        detached.age = 99
        assert record.person.age == 36
        record.person_age = 37
        assert record.person.age == 37
        assert record.person is not record.person
        record.person = detached
        assert record.person_age == 99

    def test_unpack_includes_compound_and_components(self):
        value = Person("Ada", 36)
        assert Record.person.field.unpack(value) == {
            "person": value, "person_fname": "Ada", "person_age": 36
        }
        assert Record.person.field.unpack(None) == {
            "person": None, "person_fname": None, "person_age": None
        }

    def test_assignment_failure_does_not_change_components(self):
        record = Record(person=Person("Ada", 36))
        with pytest.raises(AttributeError):
            record.person = object()
        assert record.person == Person("Ada", 36)


@pytest.mark.django_db
class TestCompoundDatabase:
    def test_round_trip_multiple_fields_and_component_update(self):
        record = Record.objects.create(person=Person("Ada", 36), alternate=Person("Lin", 24))
        loaded = Record.objects.get(pk=record.pk)
        assert loaded.person == Person("Ada", 36)
        assert loaded.alternate == Person("Lin", 24)
        loaded.person_age = 37
        loaded.save(update_fields=["person_age"])
        loaded.refresh_from_db()
        assert loaded.person == Person("Ada", 37)
        assert loaded.alternate == Person("Lin", 24)
        loaded.person = Person("Grace", 50)
        loaded.save()
        assert Record.objects.get(pk=loaded.pk).person == Person("Grace", 50)

    def test_none_clears_components_and_persists(self):
        record = Record.objects.create(person=Person("Ada", 36))
        record.person = None
        assert record.person_fname is None
        assert record.person_age is None
        record.save()
        assert Record.objects.get(pk=record.pk).person is None

    @pytest.mark.parametrize(("fname", "age"), [(None, 20), ("Ada", None), (None, None)])
    def test_partial_null_reconstructs_none(self, fname, age):
        record = Record.objects.create(person_fname=fname, person_age=age)
        loaded = Record.objects.get(pk=record.pk)
        assert loaded.person is None
        assert loaded.person_fname == fname
        assert loaded.person_age == age

    def test_zero_and_empty_string_are_values(self):
        record = Record.objects.create(person=Person("", 0))
        assert Record.objects.get(pk=record.pk).person == Person("", 0)

    def test_component_nullability_controls_database(self):
        with pytest.raises(IntegrityError), transaction.atomic():
            RequiredRecord.objects.create(person=None)

    def test_custom_pack_round_trip(self):
        record = CustomRecord.objects.create(person=("Ada", 36))
        assert CustomRecord.objects.get(pk=record.pk).person == ("Ada", 36)
        record.person = None
        record.save()
        assert CustomRecord.objects.get(pk=record.pk).person == (None, None)

    def test_abstract_inheritance_uses_each_model_components(self):
        first = DerivedRecord.objects.create(person=Person("Ada", 36))
        second = OtherDerivedRecord.objects.create(person=Person("Lin", 24))
        assert DerivedRecord.objects.get(pk=first.pk).person == Person("Ada", 36)
        assert OtherDerivedRecord.objects.get(pk=second.pk).person == Person("Lin", 24)
        for model in (DerivedRecord, OtherDerivedRecord):
            field = model._meta.get_field("person")
            assert field.model is model
            assert model.person.field is field
            assert model._meta.get_field("person_fname").model is model
        first_field = DerivedRecord._meta.get_field("person")
        second_field = OtherDerivedRecord._meta.get_field("person")
        assert first_field.subfields[0] is not second_field.subfields[0]
        assert first_field.subfields[0].instance is not second_field.subfields[0].instance

    def test_multitable_inheritance(self):
        child = ChildRecord.objects.create(person=Person("Ada", 36), note="child")
        loaded = ChildRecord.objects.get(pk=child.pk)
        assert loaded.person == Person("Ada", 36)
        loaded.person_age = 37
        loaded.save()
        assert Record.objects.get(pk=child.pk).person == Person("Ada", 37)

    def test_deferred_components_read_current_database_values(self):
        record = Record.objects.create(person=Person("Ada", 36))
        loaded = Record.objects.only("id").get(pk=record.pk)
        assert loaded.person == Person("Ada", 36)
