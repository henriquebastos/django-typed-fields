from django.core.exceptions import ValidationError
from django.db import models


class TypedField(models.Field):
    """Convert stored values to TYPE through Django's field conversion hooks."""

    TYPE = None
    FORM_FIELD = None

    def __init__(self, *args, **kwargs):
        if not self.TYPE:
            raise NotImplementedError("Class attribute TYPE must be defined in subclasses.")

        super().__init__(*args, **kwargs)
        self.validators.append(self.validate_type)

    def from_db_value(self, value, expression, connection):
        return value if value is None else self.parse_type(value)

    def parse_type(self, value):
        """Translate value errors into validation errors, but preserve programming errors."""
        try:
            return self.TYPE(value)
        except ValueError as error:
            raise ValidationError(str(error), code="invalid", params={"value": value}) from error

    def to_python(self, value):
        if isinstance(value, self.TYPE):
            return value

        if self.null and value in self.empty_values:
            return None

        return self.parse_type(value)

    def validate_type(self, value):
        return self.parse_type(value)

    def formfield(self, **kwargs):
        if self.FORM_FIELD:
            kwargs["form_class"] = self.FORM_FIELD
        return super().formfield(**kwargs)
