# Pip imports
import pytest
from django import forms
from django.core.exceptions import ValidationError as DjangoValidationError

# Internal imports
from django_typed_fields import TypedField


# --------------------
# Test Classes
# --------------------


class TestValueError(ValueError):
    """Test exception that follows *ValueError pattern."""

    __test__ = False


class TestFormField(forms.CharField):
    """Test form field for testing FORM_FIELD functionality."""

    __test__ = False


class TestTypeWithValueError:
    """Test TYPE class that raises TestValueError."""

    __test__ = False

    def __init__(self, value):
        raise TestValueError("test error")


class TestTypeWithTypeError:
    """Test TYPE class that raises TypeError."""

    __test__ = False

    def __init__(self, value):
        raise TypeError("type error")


class CompleteTypedField(TypedField):
    """Test Field with TYPE defined."""

    TYPE = str
    FORM_FIELD = TestFormField


class TypedFieldWithoutFormField(TypedField):
    """Test Field with TYPE but no FORM_FIELD."""

    TYPE = str


class TypedFieldWithCustomParseType(TypedField):
    """Test Field with custom parse_type implementation."""

    TYPE = int

    def parse_type(self, value):
        return int(value) * 2


class TypedFieldWithErrorInConstructor(TypedField):
    """Test Field that raises TestValueError in constructor."""

    TYPE = TestTypeWithValueError


class TypedFieldWithTypeErrorInConstructor(TypedField):
    """Test Field that raises TypeError in constructor."""

    TYPE = TestTypeWithTypeError


# noinspection PyAbstractClass
class TypelessField(TypedField):
    """Test Field used for validating TypedField type behavior."""


# --------------------
# Tests
# --------------------


class TestTypedField:
    """Test 'TypedField' functionality."""

    def test_type_required(self):
        """Verify instantiating TypedField without setting a TYPE errors."""
        with pytest.raises(NotImplementedError, match="Class attribute TYPE must be defined in subclasses."):
            TypelessField()

    def test_generic_parse_type_success(self):
        """Verify generic parse_type implementation works for successful cases."""
        field = CompleteTypedField()
        result = field.parse_type("test")
        assert result == "test"
        assert isinstance(result, str)

    def test_generic_parse_type_handles_value_error(self):
        """Verify generic parse_type handles *ValueError exceptions correctly."""
        field = TypedFieldWithErrorInConstructor()
        with pytest.raises(DjangoValidationError) as exc_info:
            field.parse_type("test")

        assert exc_info.value.code == "invalid"
        assert "test error" in str(exc_info.value)
        assert exc_info.value.params == {"value": "test"}
        assert isinstance(exc_info.value.__cause__, TestValueError)

    def test_generic_parse_type_reraises_non_value_errors(self):
        """Verify generic parse_type re-raises non-*ValueError exceptions."""
        field = TypedFieldWithTypeErrorInConstructor()
        with pytest.raises(TypeError, match="type error"):
            field.parse_type("test")

    def test_custom_parse_type_override(self):
        """Verify custom parse_type implementation is used when overridden."""
        field = TypedFieldWithCustomParseType()
        result = field.parse_type("5")
        assert result == 10  # Custom implementation multiplies by 2

    def test_formfield_with_form_field_defined(self):
        """Verify formfield uses FORM_FIELD when defined."""
        field = CompleteTypedField()
        form_field = field.formfield()
        assert isinstance(form_field, TestFormField)

    def test_formfield_without_form_field_defined(self):
        """Verify formfield falls back to default when FORM_FIELD is None."""
        field = TypedFieldWithoutFormField()
        form_field = field.formfield()
        # Should return whatever the parent class returns (Django's default field)
        assert form_field is not None
        assert not isinstance(form_field, TestFormField)

    def test_formfield_kwargs_preserved(self):
        """Verify formfield preserves additional kwargs."""
        field = CompleteTypedField()
        form_field = field.formfield(required=False, help_text="test help")
        assert not form_field.required
        assert form_field.help_text == "test help"


@pytest.mark.parametrize("value", [None, "", [], (), {}])
def test_nullable_empty_values_become_none(value):
    field = TypedFieldWithCustomParseType(null=True)
    assert field.to_python(value) is None


def test_to_python_preserves_typed_identity():
    field = TypedFieldWithCustomParseType()
    value = 1000
    assert field.to_python(value) is value


def test_database_none_does_not_call_constructor():
    field = TypedFieldWithErrorInConstructor()
    assert field.from_db_value(None, None, None) is None


def test_validate_type_uses_custom_parse():
    field = TypedFieldWithCustomParseType()
    assert field.validate_type("5") == 10


@pytest.mark.django_db
class TestTypedDatabase:
    def test_cooperative_charfield_round_trip(self):
        from tests.testapp.fields import Label
        from tests.testapp.models import Record

        record = Record.objects.create(label=Label("hello"))
        loaded = Record.objects.get(pk=record.pk)
        assert isinstance(loaded.label, Label)
        assert loaded.label == "hello"
        assert Record._meta.get_field("label").get_prep_value(loaded.label) == "hello"
        loaded.full_clean()

    def test_nullable_round_trip(self):
        from tests.testapp.models import Record

        record = Record.objects.create(label=None)
        assert Record.objects.get(pk=record.pk).label is None

    def test_validation_error_from_storage_conversion(self):
        from tests.testapp.models import Record

        with pytest.raises(DjangoValidationError) as caught:
            Record.objects.create(label="é")
        assert caught.value.code == "invalid"
        assert caught.value.params == {"value": "é"}
        assert isinstance(caught.value.__cause__, ValueError)
