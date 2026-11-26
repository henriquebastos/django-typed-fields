from dataclasses import dataclass

from django import forms
from django.db import models

from django_typed_fields import CompoundField, TypedField


@dataclass
class Person:
    fname: str
    age: int
    lang: str = "en_us"


class PersonField(CompoundField):
    KLASS = Person

    def __init__(self, verbose_name=None, name=None, *, max_length=20, **kwargs):
        options = {key: kwargs[key] for key in ("null", "blank") if key in kwargs}
        super().__init__(
            verbose_name,
            name,
            subfields=[
                self.subfield_factory("fname", models.CharField(max_length=max_length, **options)),
                self.subfield_factory("age", models.IntegerField(**options)),
            ],
            **kwargs,
        )
        self.max_length = max_length

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        kwargs["max_length"] = self.max_length
        return name, path, args, kwargs


class Label(str):
    def __new__(cls, value):
        if not value or not value.isascii():
            raise ValueError("Label must contain nonempty ASCII text.")
        return super().__new__(cls, value)


class LabelField(TypedField, models.CharField):
    TYPE = Label
    FORM_FIELD = forms.CharField

    def get_prep_value(self, value):
        value = self.to_python(value)
        return None if value is None else str(value)


class CustomPackField(PersonField):
    def repack(self, model_instance):
        return (model_instance.person_fname, model_instance.person_age)

    def unpack(self, obj):
        fname, age = (None, None) if obj is None else obj
        return {self.compound_field_name: obj, "person_fname": fname, "person_age": age}
