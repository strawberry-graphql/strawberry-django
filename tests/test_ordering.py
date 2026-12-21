import dataclasses
import sys
import textwrap
from types import ModuleType
from typing import Annotated, ClassVar

import pytest
import strawberry
from django.db.models import Case, Count, Value, When
from django.db.models.functions import Reverse
from strawberry import auto
from strawberry.annotation import StrawberryAnnotation
from strawberry.relay import Node
from strawberry.types import Info
from strawberry.types.base import (
    StrawberryOptional,
    get_object_definition,
)
from strawberry.types.field import StrawberryField

import strawberry_django
from strawberry_django.fields.field import StrawberryDjangoField
from strawberry_django.fields.filter_order import (
    FilterOrderField,
    FilterOrderFieldResolver,
)
from strawberry_django.ordering import Ordering
from strawberry_django.pagination import OffsetPaginated
from strawberry_django.relay import DjangoListConnection
from tests import models, utils
from tests.types import Fruit


@strawberry_django.order_type(models.Color, name="ColorOrder")
class _ColorOrder:
    pk: auto

    @strawberry_django.order_field
    def name(self, prefix, value: auto):
        return [value.resolve(f"{prefix}name")]


ColorOrder = Annotated["_ColorOrder", strawberry.lazy("tests.test_ordering")]


@strawberry_django.order_type(models.Fruit)
class FruitOrder:
    color_id: auto
    name: auto
    sweetness: auto
    color: ColorOrder | None

    @strawberry_django.order_field
    def types_number(self, queryset, prefix, value: auto):
        return queryset.annotate(
            count=Count(f"{prefix}types__id"),
            count_nulls=Case(
                When(count=0, then=Value(None)),
                default="count",
            ),
        ), [value.resolve("count_nulls")]


@strawberry_django.order_type(models.Fruit)
class CustomFruitOrder:
    reverse_name: auto

    @strawberry_django.order_field
    def order(self, info: Info, queryset, prefix):
        queryset = queryset.annotate(reverse_name=Reverse(f"{prefix}name"))
        return strawberry_django.ordering.process_ordering_default(
            self, info, queryset, prefix
        )


@strawberry_django.type(models.Fruit, ordering=FruitOrder)
class FruitWithOrder:
    id: auto
    name: auto


@strawberry_django.type(models.Fruit)
class FruitNode(Node):
    name: auto


@strawberry_django.type(models.Fruit, ordering=FruitOrder)
class FruitWithOrderNode(Node):
    name: auto


@strawberry.type
class Query:
    fruits: list[Fruit] = strawberry_django.field(ordering=FruitOrder)
    fruits_connection: DjangoListConnection[FruitNode] = strawberry_django.connection(
        ordering=FruitOrder
    )
    fruits_paginated: OffsetPaginated[Fruit] = strawberry_django.offset_paginated(
        ordering=FruitOrder
    )
    custom_order_fruits: list[Fruit] = strawberry_django.field(
        ordering=CustomFruitOrder
    )
    fruits_with_order: list[FruitWithOrder] = strawberry_django.field()
    fruits_with_order_connection: DjangoListConnection[FruitWithOrderNode] = (
        strawberry_django.connection()
    )
    fruits_with_lazy_order_connection: DjangoListConnection[FruitWithOrderNode] = (
        strawberry_django.connection(
            order=Annotated["FruitOrder", strawberry.lazy("tests.test_ordering")]
        )
    )
    fruits_with_lazy_ordering_connection: DjangoListConnection[FruitWithOrderNode] = (
        strawberry_django.connection(
            ordering=Annotated["FruitOrder", strawberry.lazy("tests.test_ordering")]
        )
    )
    fruits_with_order_paginated: OffsetPaginated[FruitWithOrder] = (
        strawberry_django.offset_paginated()
    )


@pytest.fixture
def query():
    return utils.generate_query(Query)


def test_correct_ordering_schema():
    @strawberry_django.type(models.Fruit, name="Fruit")
    class MiniFruit:
        id: auto
        name: auto

    @strawberry_django.order_type(models.Fruit, name="FruitOrder")
    class MiniFruitOrder:
        name: auto

    @strawberry.type(name="Query")
    class MiniQuery:
        fruits: list[MiniFruit] = strawberry_django.field(ordering=MiniFruitOrder)

    schema = strawberry.Schema(query=MiniQuery)
    expected = """\
    directive @oneOf on INPUT_OBJECT

    type Fruit {
      id: ID!
      name: String!
    }

    input FruitOrder @oneOf {
      name: Ordering
    }

    enum Ordering {
      ASC
      ASC_NULLS_FIRST
      ASC_NULLS_LAST
      DESC
      DESC_NULLS_FIRST
      DESC_NULLS_LAST
    }

    type Query {
      fruits(ordering: [FruitOrder!]! = []): [Fruit!]!
    }
    """
    assert textwrap.dedent(str(schema)) == textwrap.dedent(expected).strip()


def test_custom_order_method(query, fruits):
    result = query(
        "{ customOrderFruits(ordering: [{ reverseName: ASC }]) { id name } }"
    )
    assert not result.errors
    assert result.data["customOrderFruits"] == [
        {"id": "3", "name": "banana"},
        {"id": "2", "name": "raspberry"},
        {"id": "1", "name": "strawberry"},
    ]


def test_field_order_definition():
    field = StrawberryDjangoField(type_annotation=StrawberryAnnotation(FruitWithOrder))
    assert field.get_ordering() == FruitOrder
    field = StrawberryDjangoField(
        type_annotation=StrawberryAnnotation(FruitWithOrder),
        ordering=None,
    )
    assert field.get_ordering() is None


def test_type_ordering(query, fruits):
    result = query("{ fruitsWithOrder(ordering: [{ name: ASC }]) { id name } }")
    assert not result.errors

    assert result.data["fruitsWithOrder"] == [
        {"id": "3", "name": "banana"},
        {"id": "2", "name": "raspberry"},
        {"id": "1", "name": "strawberry"},
    ]


def test_type_ordering_connection(query, fruits):
    result = query(
        "{ fruitsWithOrderConnection(ordering: [{ name: ASC }]) { edges { node { name } } } }"
    )
    assert not result.errors
    assert result.data["fruitsWithOrderConnection"] == {
        "edges": [
            {"node": {"name": "banana"}},
            {"node": {"name": "raspberry"}},
            {"node": {"name": "strawberry"}},
        ]
    }


def test_type_lazy_ordering_connection(query, fruits):
    result = query(
        "{ fruitsWithLazyOrderingConnection(ordering: [{ name: ASC }]) { edges { node { name } } } }"
    )
    assert not result.errors
    assert result.data["fruitsWithLazyOrderingConnection"] == {
        "edges": [
            {"node": {"name": "banana"}},
            {"node": {"name": "raspberry"}},
            {"node": {"name": "strawberry"}},
        ]
    }


def test_type_lazy_order_connection(query, fruits):
    result = query(
        "{ fruitsWithLazyOrderConnection(ordering: [{ name: ASC }]) { edges { node { name } } } }"
    )
    assert not result.errors
    assert result.data["fruitsWithLazyOrderConnection"] == {
        "edges": [
            {"node": {"name": "banana"}},
            {"node": {"name": "raspberry"}},
            {"node": {"name": "strawberry"}},
        ]
    }


def test_type_ordering_paginated(query, fruits):
    result = query(
        "{ fruitsWithOrderPaginated(ordering: [{ name: ASC }]) { results { id name } } }"
    )
    assert not result.errors
    assert result.data["fruitsWithOrderPaginated"] == {
        "results": [
            {"id": "3", "name": "banana"},
            {"id": "2", "name": "raspberry"},
            {"id": "1", "name": "strawberry"},
        ]
    }


def test_ordering_connection(query, fruits):
    result = query(
        "{ fruitsConnection(ordering: [{ name: ASC }]) { edges { node { name } } } }"
    )
    assert not result.errors
    assert result.data["fruitsConnection"] == {
        "edges": [
            {"node": {"name": "banana"}},
            {"node": {"name": "raspberry"}},
            {"node": {"name": "strawberry"}},
        ]
    }


def test_ordering_paginated(query, fruits):
    result = query(
        "{ fruitsPaginated(ordering: [{ name: ASC }]) { results { id name } } }"
    )
    assert not result.errors
    assert result.data["fruitsPaginated"] == {
        "results": [
            {"id": "3", "name": "banana"},
            {"id": "2", "name": "raspberry"},
            {"id": "1", "name": "strawberry"},
        ]
    }


def test_asc(query, fruits):
    result = query("{ fruits(ordering: [{ name: ASC }]) { id name } }")
    assert not result.errors
    assert result.data["fruits"] == [
        {"id": "3", "name": "banana"},
        {"id": "2", "name": "raspberry"},
        {"id": "1", "name": "strawberry"},
    ]


def test_desc(query, fruits):
    result = query("{ fruits(ordering: [{ name: DESC }]) { id name } }")
    assert not result.errors
    assert result.data["fruits"] == [
        {"id": "1", "name": "strawberry"},
        {"id": "2", "name": "raspberry"},
        {"id": "3", "name": "banana"},
    ]


def test_multi_order(query, db):
    for fruit in ("strawberry", "banana", "raspberry"):
        models.Fruit.objects.create(name=fruit, sweetness=7)

    result = query(
        "{ fruits(ordering: [{ sweetness: ASC }, { name: ASC }]) { id name sweetness } }"
    )
    assert not result.errors
    assert result.data["fruits"] == [
        {"id": "2", "name": "banana", "sweetness": 7},
        {"id": "3", "name": "raspberry", "sweetness": 7},
        {"id": "1", "name": "strawberry", "sweetness": 7},
    ]


def test_relationship(query, fruits):
    def add_color(fruit, color_name):
        fruit.color = models.Color.objects.create(name=color_name)
        fruit.save()

    color_names = ["red", "dark red", "yellow"]
    for fruit, color_name in zip(fruits, color_names, strict=False):
        add_color(fruit, color_name)
    result = query(
        "{ fruits(ordering: [{ color: { name: DESC } }]) { id name color { name } } }",
    )
    assert not result.errors
    assert result.data["fruits"] == [
        {"id": "3", "name": "banana", "color": {"name": "yellow"}},
        {"id": "1", "name": "strawberry", "color": {"name": "red"}},
        {"id": "2", "name": "raspberry", "color": {"name": "dark red"}},
    ]


def test_multi_order_respected(query, db):
    yellow = models.Color.objects.create(name="yellow")
    red = models.Color.objects.create(name="red")

    f1 = models.Fruit.objects.create(
        name="strawberry",
        sweetness=1,
        color=red,
    )
    f2 = models.Fruit.objects.create(
        name="banana",
        sweetness=2,
        color=yellow,
    )
    f3 = models.Fruit.objects.create(
        name="apple",
        sweetness=0,
        color=red,
    )

    result = query("{ fruits(ordering: [{ name: ASC }, { sweetness: ASC }]) { id } }")
    assert not result.errors
    assert result.data["fruits"] == [{"id": str(f.pk)} for f in [f3, f2, f1]]

    result = query("{ fruits(ordering: [{ sweetness: DESC }, { name: ASC }]) { id } }")
    assert not result.errors
    assert result.data["fruits"] == [{"id": str(f.pk)} for f in [f2, f1, f3]]

    result = query(
        "{ fruits(ordering: [{ color: {name: ASC} }, { name: ASC }]) { id } }"
    )
    assert not result.errors
    assert result.data["fruits"] == [{"id": str(f.pk)} for f in [f3, f1, f2]]

    result = query("{ fruits(ordering: [{ color: {pk: ASC} }, { name: ASC }]) { id } }")
    assert not result.errors
    assert result.data["fruits"] == [{"id": str(f.pk)} for f in [f2, f3, f1]]

    result = query("{ fruits(ordering: [{ colorId: ASC }, { name: ASC }]) { id } }")
    assert not result.errors
    assert result.data["fruits"] == [{"id": str(f.pk)} for f in [f2, f3, f1]]

    result = query("{ fruits(ordering: [{ name: ASC }, { colorId: ASC }]) { id } }")
    assert not result.errors
    assert result.data["fruits"] == [{"id": str(f.pk)} for f in [f3, f2, f1]]


def test_order_type():
    @strawberry_django.ordering.order_type(models.Fruit)
    class FruitOrder:
        color_id: auto
        name: auto
        sweetness: auto

        @strawberry_django.order_field
        def custom_order(self, value: auto, prefix: str):
            pass

    annotated_type = StrawberryOptional(Ordering.__strawberry_definition__)  # type: ignore

    assert [
        (
            f.name,
            f.__class__,
            f.type,
            f.filter_order_resolver.__class__
            if isinstance(f, FilterOrderField) and f.filter_order_resolver
            else None,
        )
        for f in get_object_definition(FruitOrder, strict=True).fields
    ] == [
        ("color_id", StrawberryField, annotated_type, None),
        ("name", StrawberryField, annotated_type, None),
        ("sweetness", StrawberryField, annotated_type, None),
        (
            "custom_order",
            FilterOrderField,
            annotated_type,
            FilterOrderFieldResolver,
        ),
    ]


@pytest.mark.parametrize("legacy", [False, True])
def test_inherited_order_fields(legacy, fruits):
    @dataclasses.dataclass
    class NameOrder:
        name: auto
        label: ClassVar[str] = "name"
        hidden: auto
        _: dataclasses.KW_ONLY
        initial: dataclasses.InitVar[int] = 0

    sugar = strawberry.field(name="sugar", default=strawberry.UNSET)

    @dataclasses.dataclass
    class SweetnessOrder:
        sweetness: auto = sugar

    original_type = dataclasses.fields(SweetnessOrder)[0].type
    decorator = strawberry_django.order if legacy else strawberry_django.order_type

    @decorator(models.Fruit)
    class FruitOrder(NameOrder, SweetnessOrder):
        id: auto
        hidden: ClassVar[str] = "metadata"  # pyright: ignore[reportIncompatibleVariableOverride]

    @strawberry_django.type(models.Fruit)
    class Fruit:
        name: auto

    @strawberry.type
    class Query:
        fruit: list[Fruit] = (
            strawberry_django.field(order=FruitOrder)
            if legacy
            else strawberry_django.field(ordering=FruitOrder)
        )

    schema = strawberry.Schema(query=Query)
    argument = "order: {name: ASC}" if legacy else "ordering: [{name: ASC}]"
    result = schema.execute_sync(f"{{ fruit({argument}) {{ name }} }}")
    assert not result.errors
    assert result.data == {
        "fruit": [{"name": f.name} for f in sorted(fruits, key=lambda f: f.name)]
    }
    definition = get_object_definition(FruitOrder, strict=True)
    assert {f.python_name for f in definition.fields} == {"name", "sweetness", "id"}
    assert "sugar: Ordering" in str(schema)
    assert all(
        field.default is strawberry.UNSET for field in dataclasses.fields(FruitOrder)
    )
    assert dataclasses.fields(NameOrder)[0].type is auto
    assert dataclasses.fields(SweetnessOrder)[0].type is original_type


@pytest.mark.parametrize("legacy", [False, True])
def test_order_method_replaces_inherited_field(legacy):
    decorator = strawberry_django.order if legacy else strawberry_django.order_type

    @decorator(models.Fruit)
    class BaseOrder:
        name: auto

    @decorator(models.Fruit)
    class ChildOrder(BaseOrder):
        @strawberry_django.order_field
        def name(self, value: auto, prefix: str):
            return [value.resolve(f"{prefix}sweetness")]

    replacement = get_object_definition(ChildOrder, strict=True).get_field("name")
    assert isinstance(replacement, FilterOrderField)
    assert replacement.filter_order_resolver is not None


def test_legacy_order_keeps_mixin_default():
    @dataclasses.dataclass
    class Mixin:
        name: Ordering = Ordering.ASC

    @strawberry_django.order(models.Fruit)
    class ChildOrder(Mixin):
        sweetness: auto

    assert ChildOrder().name is Ordering.ASC


def test_classvar_masks_decorated_order_field():
    @strawberry_django.order_type(models.Fruit)
    class BaseOrder:
        name: auto

        @strawberry_django.order_field
        def custom(self, value: auto, prefix: str):
            return [value.resolve(f"{prefix}name")]

    @strawberry_django.order_type(models.Fruit)
    class ChildOrder(BaseOrder):
        name: ClassVar[str] = "metadata"  # pyright: ignore[reportIncompatibleVariableOverride]
        custom: ClassVar[str] = "custom metadata"  # pyright: ignore[reportIncompatibleVariableOverride]
        sweetness: auto

    assert get_object_definition(BaseOrder, strict=True).get_field("name")
    child = get_object_definition(ChildOrder, strict=True)
    assert child.get_field("name") is None
    assert child.get_field("sweetness")
    assert child.get_field("custom") is None
    assert ChildOrder.custom == "custom metadata"


def test_inherited_private_order_field():
    @dataclasses.dataclass
    class Mixin:
        cache: strawberry.Private[int] = 0

    @strawberry_django.order_type(models.Fruit)
    class ChildOrder(Mixin):
        name: auto

    assert get_object_definition(ChildOrder, strict=True).get_field("cache") is None
    assert ChildOrder(name=Ordering.ASC).cache == 0


def test_inherited_nested_order_field_is_optional():
    color_field = strawberry.field(default=strawberry.UNSET)

    @dataclasses.dataclass
    class Mixin:
        color: _ColorOrder = color_field

    @strawberry_django.order_type(models.Fruit)
    class ChildOrder(Mixin):
        name: auto

    color = get_object_definition(ChildOrder, strict=True).get_field("color")
    assert color
    assert color.type == StrawberryOptional(_ColorOrder)


def test_inherited_order_graphql_type():
    @strawberry_django.order_type(models.Fruit)
    class BaseOrder:
        color: auto = strawberry.field(
            graphql_type=_ColorOrder | None, default=strawberry.UNSET
        )

    @strawberry_django.order_type(models.Fruit)
    class ChildOrder(BaseOrder):
        name: auto

    color = get_object_definition(ChildOrder, strict=True).get_field("color")
    assert color
    assert color.type == StrawberryOptional(_ColorOrder)


def test_inherited_order_forward_reference(monkeypatch):
    module = ModuleType("order_mixins")
    monkeypatch.setitem(sys.modules, module.__name__, module)

    @dataclasses.dataclass
    class ColorMixin:
        color: "NestedColorOrder"

    ColorMixin.__module__ = module.__name__

    @strawberry_django.order_type(models.Fruit)
    class FruitOrder(ColorMixin):
        name: auto

    @strawberry_django.order_type(models.Color)
    class NestedColorOrder:
        name: auto

    monkeypatch.setattr(module, "NestedColorOrder", NestedColorOrder, raising=False)

    @strawberry.type
    class Query:
        fruit: list[Fruit] = strawberry_django.field(ordering=FruitOrder)

    assert "color: NestedColorOrder" in str(strawberry.Schema(query=Query))


def test_order_subclass_can_override_an_inherited_field():
    @strawberry_django.order_type(models.Fruit)
    class BaseOrder:
        name: auto = strawberry.field(name="fruitName", default=strawberry.UNSET)

        @strawberry_django.order_field
        def reverse_name(self, value: auto, prefix: str):
            return [value.resolve(f"{prefix}name")]

    @strawberry_django.order_type(models.Fruit)
    class FruitOrder(BaseOrder):
        name: auto = strawberry.field(name="label", default=strawberry.UNSET)

    base = get_object_definition(BaseOrder, strict=True)
    child = get_object_definition(FruitOrder, strict=True)
    base_name = base.get_field("name")
    child_name = child.get_field("name")
    assert base_name
    assert base_name.graphql_name == "fruitName"
    assert child_name
    assert child_name.graphql_name == "label"
    base_method = base.get_field("reverse_name")
    child_method = child.get_field("reverse_name")
    assert isinstance(base_method, FilterOrderField)
    assert isinstance(child_method, FilterOrderField)
    assert child_method.filter_order_resolver is base_method.filter_order_resolver


def test_order_nulls(query, db, fruits):
    t1 = models.FruitType.objects.create(name="Type1")
    t2 = models.FruitType.objects.create(name="Type2")

    f1, f2, f3 = models.Fruit.objects.all()

    f2.types.add(t1)
    f3.types.add(t1, t2)

    result = query("{ fruits(ordering: [{ typesNumber: ASC }]) { id } }")
    assert not result.errors
    assert result.data["fruits"] == [
        {"id": str(f1.id)},
        {"id": str(f2.id)},
        {"id": str(f3.id)},
    ]

    result = query("{ fruits(ordering: [{ typesNumber: DESC }]) { id } }")
    assert not result.errors
    assert result.data["fruits"] == [
        {"id": str(f3.id)},
        {"id": str(f2.id)},
        {"id": str(f1.id)},
    ]

    result = query("{ fruits(ordering: [{ typesNumber: ASC_NULLS_FIRST }]) { id } }")
    assert not result.errors
    assert result.data["fruits"] == [
        {"id": str(f1.id)},
        {"id": str(f2.id)},
        {"id": str(f3.id)},
    ]

    result = query("{ fruits(ordering: [{ typesNumber: ASC_NULLS_LAST }]) { id } }")
    assert not result.errors
    assert result.data["fruits"] == [
        {"id": str(f2.id)},
        {"id": str(f3.id)},
        {"id": str(f1.id)},
    ]

    result = query("{ fruits(ordering: [{ typesNumber: DESC_NULLS_LAST }]) { id } }")
    assert not result.errors
    assert result.data["fruits"] == [
        {"id": str(f3.id)},
        {"id": str(f2.id)},
        {"id": str(f1.id)},
    ]

    result = query("{ fruits(ordering: [{ typesNumber: DESC_NULLS_FIRST }]) { id } }")
    assert not result.errors
    assert result.data["fruits"] == [
        {"id": str(f1.id)},
        {"id": str(f3.id)},
        {"id": str(f2.id)},
    ]


def test_order_field_with_sequence(db, fruits):
    received_sequences = []

    @strawberry_django.order_type(models.Fruit)
    class SequenceFruitOrder:
        @strawberry_django.order_field
        def name(self, prefix: str, value: auto, sequence):
            received_sequences.append(sequence)
            return [value.resolve(f"{prefix}name")]

    @strawberry.type
    class Query:
        fruits: list[Fruit] = strawberry_django.field(ordering=SequenceFruitOrder)

    schema = strawberry.Schema(query=Query)

    result = schema.execute_sync("{ fruits(ordering: [{ name: ASC }]) { name } }")
    assert not result.errors
    assert result.data == {
        "fruits": [{"name": "banana"}, {"name": "raspberry"}, {"name": "strawberry"}]
    }
    assert received_sequences == [{}]
