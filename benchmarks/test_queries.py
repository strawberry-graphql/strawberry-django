from operator import itemgetter

import strawberry
from django.db.models import Count

import strawberry_django
from strawberry_django.optimizer import DjangoOptimizerExtension
from tests import models


def build_schema():
    @strawberry_django.filter_type(models.Fruit, lookups=True)
    class FruitFilter:
        name: strawberry.auto
        sweetness: strawberry.auto

    @strawberry_django.filter_type(models.Color, lookups=True)
    class ColorFilter:
        name: strawberry.auto
        fruits: FruitFilter | None

    @strawberry_django.type(models.Fruit, filters=FruitFilter)
    class Fruit:
        name: strawberry.auto

    @strawberry_django.type(models.Color, filters=ColorFilter)
    class Color:
        name: strawberry.auto
        fruit_count: int = strawberry_django.field(annotate=Count("fruits"))
        fruits: list[Fruit]

    @strawberry.type
    class Query:
        colors: list[Color] = strawberry_django.field()

    return strawberry.Schema(query=Query, extensions=[DjangoOptimizerExtension])


def test_build_filter_schema(benchmark):
    schema = benchmark(build_schema)
    assert schema.get_type_by_name("FruitFilter") is not None
    assert schema.get_type_by_name("ColorFilter") is not None


def test_optimized_nested_query(benchmark, db):
    red, blue = models.Color.objects.bulk_create([
        models.Color(name="red"),
        models.Color(name="blue"),
    ])
    models.Fruit.objects.bulk_create([
        models.Fruit(name="apple", color=red, sweetness=8),
        models.Fruit(name="cranberry", color=red, sweetness=2),
        models.Fruit(name="blueberry", color=blue, sweetness=7),
    ])
    schema = build_schema()
    query = """
        {
          colors {
            name
            fruitCount
            fruits(filters: {sweetness: {gte: 5}}) { name }
          }
        }
    """
    result = benchmark(schema.execute_sync, query)
    assert not result.errors
    assert result.data
    assert sorted(result.data["colors"], key=itemgetter("name")) == [
        {"name": "blue", "fruitCount": 1, "fruits": [{"name": "blueberry"}]},
        {"name": "red", "fruitCount": 2, "fruits": [{"name": "apple"}]},
    ]
