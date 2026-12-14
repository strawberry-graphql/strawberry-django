# ruff: file-ignore[raise-without-from-inside-except, catch-exception-or-base-exception, redefined-while-unused, pytest-raises-with-multiple-statements, builtin-variable-shadowing]
import copy
import uuid
from enum import Enum
from typing import Annotated, Any, ClassVar, cast

import pytest
import strawberry
from django.db.models import Case, Count, Q, QuerySet, Value, When
from strawberry import Info, Some, auto
from strawberry.exceptions import (
    FieldWithResolverAndDefaultValueError,
    MissingArgumentsAnnotationsError,
)
from strawberry.relay import GlobalID
from strawberry.types import ExecutionResult, get_object_definition
from strawberry.types.base import WithStrawberryObjectDefinition, get_object_definition
from typing_extensions import Self

import strawberry_django
from strawberry_django.exceptions import (
    ForbiddenFieldArgumentError,
    MissingFieldArgumentError,
)
from strawberry_django.fields import filter_types
from strawberry_django.fields.field import StrawberryDjangoField
from strawberry_django.fields.filter_order import (
    FilterOrderField,
    FilterOrderFieldResolver,
    filter_field,
)
from strawberry_django.filters import process_filters, resolve_value
from tests import models, utils
from tests.types import Fruit, FruitType, Vegetable


@strawberry.enum
class Version(Enum):
    ONE = "first"
    TWO = "second"
    THREE = "third"


@strawberry_django.filter_type(models.Vegetable, lookups=True)
class VegetableFilter:
    id: auto
    name: auto
    AND: list[Self] | None = strawberry.UNSET
    OR: list[Self] | None = strawberry.UNSET
    NOT: list[Self] | None = strawberry.UNSET


@strawberry_django.filter_type(models.Color, lookups=True)
class ColorFilter:
    id: auto
    name: auto

    @strawberry_django.filter_field
    def name_simple(self, prefix: str, value: str):
        return Q(**{f"{prefix}name": value})


@strawberry_django.filter_type(models.FruitType, lookups=True)
class FruitTypeFilter:
    name: auto
    fruits: (
        Annotated["FruitFilter", strawberry.lazy("tests.filters.test_filters_v2")]
        | None
    )


@strawberry_django.filter_type(models.Fruit, lookups=True)
class FruitFilter:
    color_id: auto
    name: auto
    sweetness: auto
    types: FruitTypeFilter | None
    color: ColorFilter | None = filter_field(filter_none=True)

    @strawberry_django.filter_field
    def types_number(
        self,
        info: Info,
        queryset: QuerySet,
        prefix,
        value: filter_types.ComparisonFilterLookup[int],
    ):
        return process_filters(
            cast("WithStrawberryObjectDefinition", value),
            queryset.annotate(
                count=Count(f"{prefix}types__id"),
                count_nulls=Case(
                    When(count=0, then=Value(None)),
                    default="count",
                ),
            ),
            info,
            "count_nulls__",
        )

    @strawberry_django.filter_field
    def double(
        self,
        queryset: QuerySet,
        prefix,
        value: bool,
    ):
        return queryset.union(queryset, all=True), Q()

    @strawberry_django.filter_field
    def filter(self, info: Info, queryset: QuerySet, prefix):
        return process_filters(
            cast("WithStrawberryObjectDefinition", self),
            queryset.filter(~Q(**{f"{prefix}name": "DARK_BERRY"})),
            info,
            prefix,
            skip_object_filter_method=True,
        )


@strawberry_django.filter_type(models.UUIDModel, lookups=True)
class UUIDModelFilter:
    id: auto


@strawberry_django.type(models.UUIDModel, filters=UUIDModelFilter)
class UUIDModelType:
    id: auto
    text: auto


@strawberry.type
class Query:
    types: list[FruitType] = strawberry_django.field(filters=FruitTypeFilter)
    fruits: list[Fruit] = strawberry_django.field(filters=FruitFilter)
    vegetables: list[Vegetable] = strawberry_django.field(filters=VegetableFilter)
    items: list[UUIDModelType] = strawberry_django.field()


@pytest.fixture
def query():
    return utils.generate_query(Query)


@pytest.mark.parametrize(
    ("value", "resolved"),
    [
        (None, None),
        (2, 2),
        ("something", "something"),
        (GlobalID("", "24"), "24"),
        (Version.ONE, Version.ONE.value),
        (
            [1, "str", GlobalID("", "24"), Version.THREE],
            [1, "str", "24", Version.THREE.value],
        ),
        # Some (inner type of Maybe) tests
        (Some("test_string"), "test_string"),
        (Some(None), None),
        (Some(Version.TWO), Version.TWO.value),
        (Some(GlobalID("FruitNode", "42")), "42"),
        (Some(Some("nested")), "nested"),
        (Some(Some(None)), None),
        (
            [Some(1), Some("test"), Some(None), Some(Version.ONE)],
            [1, "test", None, Version.ONE.value],
        ),
        ([Some(Some("foo")), Some(None)], ["foo", None]),
    ],
)
def test_resolve_value(value, resolved):
    assert resolve_value(value) == resolved


def test_filter_field_missing_prefix():
    with pytest.raises(
        MissingFieldArgumentError, match=r".*\"prefix\".*\"field_method\".*"
    ):

        @strawberry_django.filter_field
        def field_method():
            pass


def test_filter_field_missing_value():
    with pytest.raises(
        MissingFieldArgumentError, match=r".*\"value\".*\"field_method\".*"
    ):

        @strawberry_django.filter_field
        def field_method(prefix):
            pass


def test_filter_field_missing_value_annotation():
    with pytest.raises(
        MissingArgumentsAnnotationsError,
        match=r"Missing annotation.*\"value\".*\"field_method\".*",
    ):

        @strawberry_django.filter_field
        def field_method(prefix, value):
            pass


def test_filter_field():
    try:

        @strawberry_django.filter_field
        def field_method(self, root, info: Info, prefix, value: str, queryset):
            pass

    except Exception as exc:
        raise pytest.fail(f"DID RAISE {exc}")


def test_filter_field_sequence():
    with pytest.raises(
        ForbiddenFieldArgumentError,
        match=r".*\"sequence\".*\"field_method\".*",
    ):

        @strawberry_django.filter_field
        def field_method(prefix, value: auto, sequence, queryset):
            pass


def test_filter_field_forbidden_param_annotation():
    with pytest.raises(
        MissingArgumentsAnnotationsError,
        match=r".*\"forbidden_param\".*\"field_method\".*",
    ):

        @strawberry_django.filter_field
        def field_method(prefix, value: auto, queryset, forbidden_param):
            pass


def test_filter_field_forbidden_param():
    with pytest.raises(
        ForbiddenFieldArgumentError,
        match=r".*\"forbidden_param\".*\"field_method\".*",
    ):

        @strawberry_django.filter_field
        def field_method(prefix, value: auto, queryset, forbidden_param: str):
            pass


def test_filter_field_missing_queryset():
    with pytest.raises(
        MissingFieldArgumentError, match=r".*\"queryset\".*\"filter\".*"
    ):

        @strawberry_django.filter_field
        def filter(prefix):
            pass


def test_filter_field_value_forbidden_on_object():
    with pytest.raises(ForbiddenFieldArgumentError, match=r".*\"value\".*\"filter\".*"):

        @strawberry_django.filter_field
        def field_method(prefix, queryset, value: auto):
            pass

        @strawberry_django.filter_field
        def filter(prefix, queryset, value: auto):
            pass


def test_filter_field_on_object():
    try:

        @strawberry_django.filter_field
        def filter(self, root, info: Info, prefix, queryset):
            pass

    except Exception as exc:
        raise pytest.fail(f"DID RAISE {exc}")


def test_filter_field_method():
    @strawberry_django.filter_type(models.Fruit)
    class Filter:
        @strawberry_django.order_field
        def custom_filter(self, root, info: Info, prefix, value: auto, queryset):
            assert self == filter_, "Unexpected self passed"
            assert root == filter_, "Unexpected root passed"
            assert info == fake_info, "Unexpected info passed"
            assert prefix == "ROOT", "Unexpected prefix passed"
            assert value == "SOMETHING", "Unexpected value passed"
            assert queryset == qs, "Unexpected queryset passed"
            return Q(name=1)

    filter_: Any = Filter(custom_filter="SOMETHING")  # type: ignore
    fake_info: Any = object()
    qs: Any = object()

    with pytest.warns(UserWarning, match="does not end with '__'"):
        q_object = process_filters(filter_, qs, fake_info, prefix="ROOT")[1]
    assert q_object, "Filter was not called"


def test_filter_method_overriding_a_parent_method_can_call_super():
    @strawberry_django.filter_type(models.Fruit)
    class BaseFilter:
        @strawberry_django.filter_field
        def search(self, prefix: str, value: str) -> Q:
            return Q(**{f"{prefix}name__icontains": value})

    @strawberry_django.filter_type(models.Fruit)
    class Filter(BaseFilter):
        @strawberry_django.filter_field
        def search(self, prefix: str, value: str) -> Q:
            parent = super().search(prefix, value)  # type: ignore
            return parent | Q(**{f"{prefix}color__name": value})

    filter_: Any = Filter(search="red")  # type: ignore
    q_object = process_filters(filter_, models.Fruit.objects.all(), None)[1]

    assert q_object == Q(name__icontains="red") | Q(color__name="red")


def test_filter_methods_can_be_class_and_static_methods():
    @strawberry_django.filter_type(models.Fruit)
    class Filter:
        @strawberry_django.filter_field
        @classmethod
        def by_name(cls, prefix: str, value: str) -> Q:
            return Q(**{f"{prefix}{cls.name_lookup}": value})

        @strawberry_django.filter_field
        @staticmethod
        def by_color(prefix: str, value: str) -> Q:
            return Q(**{f"{prefix}color__name": value})

        name_lookup: ClassVar[str] = "name"

    # an inherited class method gets the subclass as `cls`
    @strawberry_django.filter_type(models.Fruit)
    class ExactFilter(Filter):
        name_lookup: ClassVar[str] = "name__exact"

    for filter_type, lookup in ((Filter, "name"), (ExactFilter, "name__exact")):
        filter_: Any = filter_type(by_name="apple", by_color="red")  # type: ignore
        q_object = process_filters(filter_, models.Fruit.objects.all(), None)[1]

        assert q_object == Q(**{lookup: "apple"}) & Q(color__name="red")


def test_filter_methods_cannot_have_a_default():
    with pytest.raises(FieldWithResolverAndDefaultValueError):

        @strawberry_django.filter_type(models.Fruit)
        class Filter:
            @strawberry_django.filter_field(default="apple")
            def search(self, prefix: str, value: str) -> Q:
                return Q(**{f"{prefix}name": value})


def test_filter_methods_are_kept_when_their_field_is_copied():
    @strawberry_django.filter_type(models.Fruit)
    class Filter:
        @strawberry_django.filter_field
        def search(self, prefix: str, value: str) -> Q:
            return Q(**{f"{prefix}name": value})

    field = next(
        f
        for f in get_object_definition(Filter, strict=True).fields
        if f.name == "search"
    )

    assert isinstance(field, FilterOrderField)
    assert copy.copy(field).filter_order_resolver is field.filter_order_resolver


def test_filter_object_method():
    @strawberry_django.filters.filter_type(models.Fruit)
    class Filter:
        @strawberry_django.filter_field
        def field_filter(self, value: str, prefix):
            raise AssertionError("Never called due to object filter override")

        @strawberry_django.filter_field
        def filter(self, root, info: Info, prefix, queryset):
            assert self == filter_, "Unexpected self passed"
            assert root == filter_, "Unexpected root passed"
            assert info == fake_info, "Unexpected info passed"
            assert prefix == "ROOT", "Unexpected prefix passed"
            assert queryset == qs, "Unexpected queryset passed"
            return queryset, Q(name=1)

    filter_: Any = Filter()
    fake_info: Any = object()
    qs: Any = object()

    with pytest.warns(UserWarning, match="does not end with '__'"):
        q_object = process_filters(filter_, qs, fake_info, prefix="ROOT")[1]
    assert q_object, "Filter was not called"


def test_filter_value_resolution():
    @strawberry_django.filters.filter_type(models.Fruit)
    class Filter:
        id: strawberry_django.ComparisonFilterLookup[GlobalID] | None

    gid = GlobalID("FruitNode", "125")
    filter_: Any = Filter(
        id=strawberry_django.ComparisonFilterLookup(
            exact=gid, range=strawberry_django.RangeLookup(start=gid, end=gid)
        )
    )
    object_: Any = object()
    q = process_filters(filter_, object_, object_)[1]
    assert q == Q(id__exact="125", id__range=["125", "125"])


def test_filter_method_value_resolution():
    @strawberry_django.filters.filter_type(models.Fruit)
    class Filter:
        @strawberry_django.filter_field(resolve_value=True)
        def field_filter_resolved(self, value: GlobalID, prefix):
            assert isinstance(value, str)
            return Q()

        @strawberry_django.filter_field
        def field_filter_skip_resolved(self, value: GlobalID, prefix):
            assert isinstance(value, GlobalID)
            return Q()

    gid = GlobalID("FruitNode", "125")
    filter_: Any = Filter(field_filter_resolved=gid, field_filter_skip_resolved=gid)  # type: ignore
    object_: Any = object()
    process_filters(filter_, object_, object_)


def test_filter_type():
    @strawberry_django.filter_type(models.Fruit, lookups=True)
    class FruitOrder:
        id: auto
        name: auto
        sweetness: auto

        @strawberry_django.filter_field
        def custom_filter(self, value: str, prefix: str):
            pass

        @strawberry_django.filter_field
        def custom_filter2(
            self, value: filter_types.BaseFilterLookup[str], prefix: str
        ):
            pass

    assert [
        (
            f.name,
            f.__class__,
            f.type.of_type.__name__,  # type: ignore
            f.filter_order_resolver.__class__
            if isinstance(f, FilterOrderField) and f.filter_order_resolver
            else None,
        )
        for f in get_object_definition(FruitOrder, strict=True).fields
        if f.name not in {"NOT", "AND", "OR", "DISTINCT"}
    ] == [
        ("id", StrawberryDjangoField, "BaseFilterLookup", None),
        ("name", StrawberryDjangoField, "StrFilterLookup", None),
        ("sweetness", StrawberryDjangoField, "ComparisonFilterLookup", None),
        (
            "custom_filter",
            FilterOrderField,
            "str",
            FilterOrderFieldResolver,
        ),
        (
            "custom_filter2",
            FilterOrderField,
            "BaseFilterLookup",
            FilterOrderFieldResolver,
        ),
    ]


def test_filter_methods(query, db, fruits):
    t1 = models.FruitType.objects.create(name="Type1")
    t2 = models.FruitType.objects.create(name="Type2")

    f1, f2, f3 = models.Fruit.objects.all()
    _ = models.Fruit.objects.create(name="DARK_BERRY")

    f2.types.add(t1)
    f3.types.add(t1, t2)

    result = query("""
    {
        fruits(filters: {
            typesNumber: { gt: 1 }
            NOT: { color: { nameSimple: "sample" } }
            OR: {
                typesNumber: { isNull: true }
            }
        }) { id } }
    """)

    assert not result.errors
    assert result.data["fruits"] == [
        {"id": str(f1.id)},
        {"id": str(f3.id)},
    ]


def test_filter_distinct(query, db, fruits):
    t1 = models.FruitType.objects.create(name="type_1")
    t2 = models.FruitType.objects.create(name="type_2")

    f1 = models.Fruit.objects.all()[0]

    f1.types.add(t1, t2)

    result = query("""
    {
        fruits(
            filters: {types: { name: { iContains: "type" } } }
        ) { id name }
    }
    """)
    assert not result.errors
    assert len(result.data["fruits"]) == 2

    result = query("""
    {
        fruits(
            filters: {
                DISTINCT: true,
                types: { name: { iContains: "type" } }
            }
        ) { id name }
    }
    """)
    assert not result.errors
    assert len(result.data["fruits"]) == 1


def test_filter_and_or_not(query, db):
    v1 = models.Vegetable.objects.create(
        name="v1", description="d1", world_production=100
    )
    v2 = models.Vegetable.objects.create(
        name="v2", description="d2", world_production=200
    )
    v3 = models.Vegetable.objects.create(
        name="v3", description="d3", world_production=300
    )

    # Test impossible AND
    result = query("""
    {
        vegetables(filters: { AND: [{ name: { exact: "v1" } }, { name: { exact: "v2" } }] }) { id }
    }
    """)
    assert not result.errors
    assert len(result.data["vegetables"]) == 0

    # Test AND with contains
    result = query("""
    {
        vegetables(filters: { AND: [{ name: { contains: "v" } }, { name: { contains: "2" } }] }) { id }
    }
    """)
    assert not result.errors
    assert len(result.data["vegetables"]) == 1
    assert result.data["vegetables"][0]["id"] == str(v2.pk)

    # Test OR
    result = query("""
    {
        vegetables(filters: { OR: [{ name: { exact: "v1" } }, { name: { exact: "v3" } }] }) { id }
    }
    """)
    assert not result.errors
    assert len(result.data["vegetables"]) == 2
    assert {
        result.data["vegetables"][0]["id"],
        result.data["vegetables"][1]["id"],
    } == {str(v1.pk), str(v3.pk)}

    # Test NOT
    result = query("""
    {
        vegetables(filters: { NOT: [{ name: { exact: "v1" } }, { name: { exact: "v2" } }] }) { id }
    }
    """)
    assert not result.errors
    assert len(result.data["vegetables"]) == 1
    assert result.data["vegetables"][0]["id"] == str(v3.pk)

    # Test interaction with simple filters. No matches due to AND logic relative to simple filters.
    result = query(
        """
    {
        vegetables(filters: { id: { exact: """
        + str(v1.pk)
        + """ }, AND: [{ name: { exact: "v2" } }] }) { id }
    }
    """
    )
    assert not result.errors
    assert len(result.data["vegetables"]) == 0

    # Test interaction with simple filters. Match on same record
    result = query(
        """
    {
        vegetables(filters: { id: { exact: """
        + str(v1.pk)
        + """ }, AND: [{ name: { exact: "v1" } }] }) { id }
    }
    """
    )
    assert not result.errors
    assert len(result.data["vegetables"]) == 1
    assert result.data["vegetables"][0]["id"] == str(v1.pk)


def test_filter_none(query, db):
    yellow = models.Color.objects.create(name="yellow")
    models.Fruit.objects.create(name="banana", color=yellow)

    f1 = models.Fruit.objects.create(name="unknown")
    f2 = models.Fruit.objects.create(name="unknown2")

    result = query("""
    {
        fruits(filters: {color: null}) { id }
    }
    """)

    assert not result.errors
    assert result.data["fruits"] == [
        {"id": str(f1.id)},
        {"id": str(f2.id)},
    ]


def test_empty_resolver_filter():
    @strawberry.type
    class Query:
        @strawberry.field
        def fruits(self, filters: FruitFilter) -> list[Fruit]:
            queryset = models.Fruit.objects.none()
            info: Any = object()
            return cast(
                "list[Fruit]", strawberry_django.filters.apply(filters, queryset, info)
            )

    query = utils.generate_query(Query)
    result = query('{ fruits(filters: { name: { exact: "strawberry" } }) { name } }')
    assert isinstance(result, ExecutionResult)
    assert not result.errors
    assert result.data is not None
    assert result.data["fruits"] == []


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
async def test_async_resolver_filter(fruits):
    @strawberry.type
    class Query:
        @strawberry.field
        async def fruits(self, filters: FruitFilter) -> list[Fruit]:
            queryset = models.Fruit.objects.all()
            info: Any = object()
            queryset = strawberry_django.filters.apply(filters, queryset, info)
            # cast fixes funny typing issue between list and List
            return cast("list[Fruit]", [fruit async for fruit in queryset])

    query = utils.generate_query(Query)
    result = await query(  # type: ignore
        '{ fruits(filters: { name: { exact: "strawberry" } }) { name } }'
    )
    assert isinstance(result, ExecutionResult)
    assert not result.errors
    assert result.data is not None
    assert result.data["fruits"] == [
        {"name": "strawberry"},
    ]


def test_resolve_value_some_with_range_lookup():
    range_lookup = strawberry_django.RangeLookup(
        start=Some(GlobalID("FruitNode", "10")),
        end=Some(GlobalID("FruitNode", "20")),
    )
    assert resolve_value(range_lookup.start) == "10"
    assert resolve_value(range_lookup.end) == "20"


def test_resolve_value_some_with_comparison_filter_lookup():
    gid = GlobalID("FruitNode", "125")
    filter_lookup = strawberry_django.ComparisonFilterLookup(
        exact=Some(gid),
        range=strawberry_django.RangeLookup(start=Some(gid), end=Some(gid)),
    )

    @strawberry_django.filters.filter_type(models.Fruit)
    class Filter:
        id: strawberry_django.ComparisonFilterLookup[GlobalID] | None

    filter_: Any = Filter(id=filter_lookup)  # type: ignore[arg-type]
    object_: Any = object()
    q = process_filters(filter_, object_, object_)[1]
    assert q == Q(id__exact="125", id__range=["125", "125"])


def test_filter_method_some_value_resolution():
    received_values: dict[str, Any] = {}

    @strawberry_django.filters.filter_type(models.Fruit)
    class Filter:
        @strawberry_django.filter_field(resolve_value=True)
        def field_filter_resolved(self, value: GlobalID, prefix):
            received_values["resolved"] = value
            return Q()

        @strawberry_django.filter_field
        def field_filter_unset(self, value: GlobalID, prefix):
            received_values["unset"] = value
            return Q()

    gid = GlobalID("FruitNode", "125")
    filter_: Any = Filter(
        field_filter_resolved=Some(gid),  # type: ignore[arg-type]
        field_filter_unset=Some(gid),  # type: ignore[arg-type]
    )
    object_: Any = object()
    process_filters(filter_, object_, object_)

    assert isinstance(received_values["resolved"], str)
    assert received_values["resolved"] == "125"
    # When resolve_value is UNSET for filter methods, Some wrapper is kept
    assert isinstance(received_values["unset"], Some)
    assert received_values["unset"].value == gid


def test_filter_with_some_enum_value():
    filter_lookup = strawberry_django.ComparisonFilterLookup(
        exact=Some(Version.TWO),
    )
    assert resolve_value(filter_lookup.exact) == "second"


def test_filter_with_some_in_list():
    filter_lookup = strawberry_django.BaseFilterLookup(
        in_list=[Some(GlobalID("FruitNode", "1")), Some(GlobalID("FruitNode", "2"))],
    )
    resolved = resolve_value(filter_lookup.in_list)
    assert resolved == ["1", "2"]


def test_filter_with_nested_some():
    nested = Some(Some(Some(GlobalID("FruitNode", "42"))))
    assert resolve_value(nested) == "42"


def test_filter_with_some_none():
    assert resolve_value(Some(None)) is None
    assert resolve_value(Some(Some(None))) is None


def test_process_filters_with_some_wrapped_values():
    @strawberry_django.filters.filter_type(models.Fruit)
    class Filter:
        name: strawberry_django.StrFilterLookup | None

    name_lookup = strawberry_django.StrFilterLookup(
        exact=Some("strawberry"),  # type: ignore[arg-type]
        contains=Some("berry"),  # type: ignore[arg-type]
    )
    filter_: Any = Filter(name=name_lookup)
    object_: Any = object()
    _, q = process_filters(filter_, object_, object_)
    assert set(q.children) == {
        ("name__exact", "strawberry"),
        ("name__contains", "berry"),
    }


def test_str_filter_lookup_without_type_parameter():
    @strawberry_django.filters.filter_type(models.Fruit)
    class FruitFilter:
        name: strawberry_django.StrFilterLookup | None

    @strawberry_django.type(models.Fruit, filters=FruitFilter)
    class FruitType:
        name: auto

    @strawberry.type
    class Query:
        fruits: list[FruitType] = strawberry_django.field()

    schema = strawberry.Schema(query=Query)
    assert "input StrFilterLookup {" in schema.as_str()


def test_date_filter_lookup_without_type_parameter():
    @strawberry_django.filters.filter_type(models.Fruit)
    class FruitFilter:
        date: strawberry_django.DateFilterLookup | None

    @strawberry_django.type(models.Fruit, filters=FruitFilter)
    class FruitType:
        name: auto

    @strawberry.type
    class Query:
        fruits: list[FruitType] = strawberry_django.field()

    schema = strawberry.Schema(query=Query)
    assert "input DateFilterLookup {" in schema.as_str()


def test_time_filter_lookup_without_type_parameter():
    @strawberry_django.filters.filter_type(models.Fruit)
    class FruitFilter:
        time: strawberry_django.TimeFilterLookup | None

    @strawberry_django.type(models.Fruit, filters=FruitFilter)
    class FruitType:
        name: auto

    @strawberry.type
    class Query:
        fruits: list[FruitType] = strawberry_django.field()

    schema = strawberry.Schema(query=Query)
    assert "input TimeFilterLookup {" in schema.as_str()


def test_datetime_filter_lookup_without_type_parameter():
    @strawberry_django.filters.filter_type(models.Fruit)
    class FruitFilter:
        created_at: strawberry_django.DatetimeFilterLookup | None

    @strawberry_django.type(models.Fruit, filters=FruitFilter)
    class FruitType:
        name: auto

    @strawberry.type
    class Query:
        fruits: list[FruitType] = strawberry_django.field()

    schema = strawberry.Schema(query=Query)
    assert "input DatetimeFilterLookup {" in schema.as_str()


def test_process_filters_with_some_global_id_in_lookup():
    @strawberry_django.filters.filter_type(models.Fruit)
    class Filter:
        id: strawberry_django.BaseFilterLookup[GlobalID] | None

    id_lookup = strawberry_django.BaseFilterLookup(
        exact=Some(GlobalID("FruitNode", "42")),
        in_list=[
            Some(GlobalID("FruitNode", "1")),
            Some(GlobalID("FruitNode", "2")),
        ],
    )
    filter_: Any = Filter(id=id_lookup)  # type: ignore[arg-type]
    object_: Any = object()
    _, q = process_filters(filter_, object_, object_)
    assert dict(q.children) == {"id__exact": "42", "id__in": ["1", "2"]}


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("lookup_name", "value_getter"),
    [
        ("exact", lambda u: f'"{u}"'),
        ("iExact", lambda u: f'"{u}"'),
        ("inList", lambda u: f'["{u}"]'),
        ("contains", lambda u: f'"{u[5:10]}"'),
        ("iContains", lambda u: f'"{u[5:10].upper()}"'),
        ("startsWith", lambda u: f'"{u[:5]}"'),
        ("iStartsWith", lambda u: f'"{u[:5].upper()}"'),
        ("endsWith", lambda u: f'"{u[-5:]}"'),
        ("iEndsWith", lambda u: f'"{u[-5:].upper()}"'),
        ("regex", lambda u: f'"{u[:5]}.*"'),
        ("iRegex", lambda u: f'"{u[:5].upper()}.*"'),
    ],
)
def test_uuid_lookup_string_filters(query, lookup_name, value_getter):
    """Test that UUID fields support string-based partial lookups and exact matches.

    Verifies that lookups like contains, startsWith, regex, etc., accept string inputs
    and correctly filter UUIDs, in addition to standard exact/inList matches.
    """
    instance = models.UUIDModel.objects.create(text="test")
    uuid_str = str(instance.id)
    filter_value = value_getter(uuid_str)

    result = query(f"""
        query {{
            items(filters: {{ id: {{ {lookup_name}: {filter_value} }} }}) {{
                id
                text
            }}
        }}
    """)

    assert not result.errors
    assert len(result.data["items"]) == 1
    assert result.data["items"][0]["id"] == uuid_str


def test_filterlookup_str_emits_warning():
    with pytest.warns(UserWarning, match="FilterLookup\\[str\\].*Use StrFilterLookup"):
        filter_types.FilterLookup[str]


def test_filterlookup_uuid_emits_warning():
    with pytest.warns(UserWarning, match="FilterLookup\\[UUID\\].*Use StrFilterLookup"):
        filter_types.FilterLookup[uuid.UUID]


def test_skip_filter_field():
    @strawberry_django.filter_type(models.Fruit)
    class Filter:
        name: auto
        min_similarity: float | None = strawberry_django.filter_field(
            default=0.3, skip_queryset_filter=True
        )

        @strawberry_django.filter_field
        def filter(self, queryset: QuerySet, prefix: str):
            if self.min_similarity is not None:
                return queryset, Q(**{f"{prefix}name": self.min_similarity})
            return queryset, Q()

    filter_: Any = Filter(name="apple", min_similarity=0.5)
    qs: Any = object()
    fake_info: Any = object()

    # Object-level filter method can access self.min_similarity
    _, q = process_filters(filter_, qs, fake_info)
    assert Q(name=0.5) == q

    # Field-iteration path: min_similarity is skipped, only name produces a Q
    _, q = process_filters(filter_, qs, fake_info, skip_object_filter_method=True)
    assert Q(name="apple") == q


def test_required_filter_field(db, fruits):
    @strawberry_django.filter_type(models.Fruit, lookups=True)
    class Filter:
        name: auto

        @strawberry_django.filter_field(required=True)
        def search(self, prefix: str, value: str) -> Q:
            return Q(**{f"{prefix}name__icontains": value})

        @strawberry_django.filter_field
        def starts_with(self, prefix: str, value: str) -> Q:
            return Q(**{f"{prefix}name__startswith": value})

    @strawberry_django.type(models.Fruit, filters=Filter)
    class FruitType:
        name: auto

    @strawberry.type
    class Query:
        fruits: list[FruitType] = strawberry_django.field()

    schema = strawberry.Schema(query=Query)
    assert "  search: String!\n" in schema.as_str()
    assert "  startsWith: String\n" in schema.as_str()

    result = schema.execute_sync('{ fruits(filters: { search: "berry" }) { name } }')
    assert not result.errors
    assert result.data == {"fruits": [{"name": "strawberry"}, {"name": "raspberry"}]}

    result = schema.execute_sync('{ fruits(filters: { startsWith: "b" }) { name } }')
    assert result.errors
    assert "to include required field 'search'" in result.errors[0].message
