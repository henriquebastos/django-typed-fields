from django.db import models

from .fields import CustomPackField, LabelField, PersonField


class Record(models.Model):
    person = PersonField("Primary person", max_length=73, null=True, blank=True)
    alternate = PersonField(max_length=41, null=True, blank=True)
    label = LabelField(max_length=40, null=True, blank=True)


class RequiredRecord(models.Model):
    person = PersonField()


class AbstractRecord(models.Model):
    person = PersonField(max_length=37, null=True)

    class Meta:
        abstract = True


class DerivedRecord(AbstractRecord):
    pass


class OtherDerivedRecord(AbstractRecord):
    pass


class ChildRecord(Record):
    note = models.CharField(max_length=50, default="")


class CustomRecord(models.Model):
    person = CustomPackField(null=True)
