from copy import deepcopy
import inspect

from attr import define
from django.core.exceptions import FieldDoesNotExist, ImproperlyConfigured
from django.db import models


class CompoundDescriptor:
    def __init__(self, field):
        self.field = field

    def __get__(self, model_instance, cls=None):
        if model_instance is None:
            return self
        return self.field.repack(model_instance)

    def __set__(self, instance, value):
        components = self.field.unpack(value)
        instance.__dict__.update(components)


@define
class Subfield:
    name: str
    instance: models.Field
    prefix: str = ""
    sep: str = "_"

    def __str__(self):
        return self.model_attr

    def value_for(self, model_instance):
        return getattr(model_instance, str(self))

    @property
    def obj_attr(self):
        return self.name

    @property
    def model_attr(self):
        return f"{self.prefix}{self.sep}{self.name}"

    def is_added_to(self, model):
        try:
            return model._meta.get_field(str(self))
        except FieldDoesNotExist:
            return None

    def add_to_class_once(self, model):
        # Migration states already contain the component fields.
        if self.is_added_to(model):
            return
        model.add_to_class(str(self), self.instance)


class CompoundField(models.Field):
    """Reconstruct a detached value from scalar columns. Use concrete subclasses."""

    KLASS = None

    def __init__(self, verbose_name=None, name=None, klass=None, subfields=(), **kwargs):
        assert subfields, "Subfields must be provided."
        self.subfields = subfields
        self.klass = klass or self.KLASS
        assert self.klass, "CompoundField requires you provide a klass."

        if self._is_using_default_pack():
            AutoPackChecker(self.klass, self.subfields).ensure_alignment()

        super().__init__(verbose_name, name, **kwargs)

    def __deepcopy__(self, memo):
        # Abstract model inheritance must not share mutable component definitions.
        result = super().__deepcopy__(memo)
        result.subfields = deepcopy(self.subfields, memo)
        return result

    def _is_using_default_pack(self):
        return type(self).repack is CompoundField.repack or type(self).unpack is CompoundField.unpack

    def get_attname_column(self):
        attname, column = super().get_attname_column()
        return attname, None

    def contribute_to_class(self, model_class, field_name, **kwargs):
        super().contribute_to_class(model_class, field_name, **kwargs)
        self.compound_field_name = field_name

        for subfield in self.subfields:
            subfield.prefix = field_name
            subfield.add_to_class_once(model=model_class)

        setattr(model_class, field_name, CompoundDescriptor(self))

    @staticmethod
    def subfield_factory(name, instance, prefix="", sep="_"):
        return Subfield(name, instance, prefix=prefix, sep=sep)

    def repack(self, model_instance):
        """Construct a fresh value, or return None if any component is None."""
        kwargs = {field.obj_attr: field.value_for(model_instance) for field in self.subfields}
        if any(value is None for value in kwargs.values()):
            return None
        return self.klass(**kwargs)

    def unpack(self, obj):
        """Map an object to component attributes. None clears every component."""
        components = {
            field.model_attr: None if obj is None else getattr(obj, field.obj_attr)
            for field in self.subfields
        }
        return {self.compound_field_name: obj, **components}


class SubfieldsExceedingError(ImproperlyConfigured):
    pass


class SubfieldsMissingError(ImproperlyConfigured):
    pass


class AutoPackChecker:
    def __init__(self, klass, subfields):
        self.klass = klass
        self.subfields = subfields

    @staticmethod
    def subfields_names(subfields):
        return {subfield.name for subfield in subfields}

    @staticmethod
    def klass_arguments(klass):
        signature = inspect.signature(klass.__init__)
        parameters = signature.parameters
        args = {key for key, param in parameters.items() if param.default == param.empty and key != "self"}
        kwargs = {key for key, param in parameters.items() if param.default != param.empty}
        return args, kwargs

    def match(self):
        args, kwargs = self.klass_arguments(self.klass)
        names = self.subfields_names(self.subfields)
        return names - (args | kwargs), args - names

    def ensure_alignment(self):
        subfields_exceeding, subfields_missing = self.match()
        if subfields_exceeding:
            raise SubfieldsExceedingError(
                f"The subfields {subfields_exceeding} have no correspondence on {self.klass}."
            )
        if subfields_missing:
            raise SubfieldsMissingError(f"Missing subfield {subfields_missing} to match {self.klass} required args.")

    def __bool__(self):
        return self.match() == (set(), set())
