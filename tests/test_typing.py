"""Typing tests, checked by pyright with the rest of the repository."""

from collections.abc import Iterable

import strawberry
from strawberry import relay
from typing_extensions import assert_type

import strawberry_django
from strawberry_django.fields.field import StrawberryDjangoField
from strawberry_django.mutations.fields import DjangoMutationBase
from strawberry_django.pagination import OffsetPaginated
from strawberry_django.relay import DjangoListConnection

from . import models


@strawberry_django.type(models.Fruit)
class Fruit:
    name: str = strawberry_django.field(description="Name")
    is_ripe: bool = strawberry_django.field(description="Ripe")

    @strawberry_django.field(only=["name"])
    def upper(self) -> str:
        return self.name.upper()


@strawberry_django.type(models.Fruit)
class FruitNode(relay.Node):
    name: strawberry.auto


def test_field_attribute_keeps_the_annotated_type():
    fruit = Fruit(name="kiwi", is_ripe=True)

    assert assert_type(fruit.name, str) == "kiwi"
    assert assert_type(fruit.is_ripe, bool) is True


def test_field_with_options_decorates_into_a_field():
    @strawberry_django.connection(DjangoListConnection[FruitNode])
    def connection() -> Iterable[models.Fruit]: ...

    @strawberry_django.offset_paginated(OffsetPaginated[Fruit])
    def paginated() -> Iterable[models.Fruit]: ...

    assert isinstance(
        assert_type(Fruit.upper, StrawberryDjangoField), StrawberryDjangoField
    )
    assert isinstance(
        assert_type(connection, StrawberryDjangoField), StrawberryDjangoField
    )
    assert isinstance(
        assert_type(paginated, StrawberryDjangoField), StrawberryDjangoField
    )


def test_mutation_with_options_decorates_into_a_mutation():
    @strawberry_django.mutation(description="Double")
    def double(value: int) -> int: ...

    @strawberry_django.input_mutation(description="Triple")
    def triple(value: int) -> int: ...

    assert isinstance(assert_type(double, DjangoMutationBase), DjangoMutationBase)
    assert isinstance(assert_type(triple, DjangoMutationBase), DjangoMutationBase)
