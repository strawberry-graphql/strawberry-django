from collections.abc import Awaitable
from typing import Any

import pytest
import strawberry
from strawberry import BasePermission, Info

import strawberry_django
from strawberry_django.optimizer import DjangoOptimizerExtension
from strawberry_django.pagination import OffsetPaginated
from tests import models


@pytest.mark.django_db(transaction=True)
async def test_with_async_permission(db):
    class AsyncPermission(BasePermission):
        async def has_permission(  # type: ignore
            self,
            source: Any,
            info: Info,
            **kwargs: Any,
        ) -> bool | Awaitable[bool]:
            return True

    @strawberry_django.type(models.Fruit)
    class Fruit:
        name: strawberry.auto

    @strawberry_django.type(models.Color)
    class Color:
        name: strawberry.auto
        fruits: list[Fruit] = strawberry_django.field(
            permission_classes=[AsyncPermission]
        )

    @strawberry.type(name="Query")
    class Query:
        colors: list[Color] = strawberry_django.field()

    red = await models.Color.objects.acreate(name="Red")
    yellow = await models.Color.objects.acreate(name="Yellow")

    await models.Fruit.objects.acreate(name="Apple", color=red)
    await models.Fruit.objects.acreate(name="Banana", color=yellow)
    await models.Fruit.objects.acreate(name="Strawberry", color=red)

    schema = strawberry.Schema(query=Query)
    query = """
        query {
          colors {
            name
            fruits {
              name
            }
          }
        }
    """

    result = await schema.execute(query)
    assert result.errors is None
    assert result.data == {
        "colors": [
            {
                "name": "Red",
                "fruits": [
                    {"name": "Apple"},
                    {"name": "Strawberry"},
                ],
            },
            {
                "name": "Yellow",
                "fruits": [{"name": "Banana"}],
            },
        ]
    }


@pytest.mark.django_db(transaction=True)
async def test_with_async_permission_and_optimizer(db):
    class AsyncPermission(BasePermission):
        async def has_permission(  # type: ignore
            self,
            source: Any,
            info: Info,
            **kwargs: Any,
        ) -> bool | Awaitable[bool]:
            return True

    @strawberry_django.type(models.Fruit)
    class Fruit:
        name: strawberry.auto

    @strawberry_django.type(models.Color)
    class Color:
        name: strawberry.auto
        fruits: list[Fruit] = strawberry_django.field(
            permission_classes=[AsyncPermission]
        )

    @strawberry.type(name="Query")
    class Query:
        colors: list[Color] = strawberry_django.field()

    red = await models.Color.objects.acreate(name="Red")
    yellow = await models.Color.objects.acreate(name="Yellow")

    await models.Fruit.objects.acreate(name="Apple", color=red)
    await models.Fruit.objects.acreate(name="Banana", color=yellow)
    await models.Fruit.objects.acreate(name="Strawberry", color=red)

    schema = strawberry.Schema(
        query=Query,
        extensions=[DjangoOptimizerExtension],
    )
    query = """
        query {
          colors {
            name
            fruits {
              name
            }
          }
        }
    """

    result = await schema.execute(query)
    assert result.errors is None
    assert result.data == {
        "colors": [
            {
                "name": "Red",
                "fruits": [
                    {"name": "Apple"},
                    {"name": "Strawberry"},
                ],
            },
            {
                "name": "Yellow",
                "fruits": [{"name": "Banana"}],
            },
        ]
    }


@pytest.mark.django_db(transaction=True)
def test_with_sync_permission(db):
    class AsyncPermission(BasePermission):
        def has_permission(
            self,
            source: Any,
            info: Info,
            **kwargs: Any,
        ) -> bool | Awaitable[bool]:
            return True

    @strawberry_django.type(models.Fruit)
    class Fruit:
        name: strawberry.auto

    @strawberry_django.type(models.Color)
    class Color:
        name: strawberry.auto
        fruits: list[Fruit] = strawberry_django.field(
            permission_classes=[AsyncPermission]
        )

    @strawberry.type(name="Query")
    class Query:
        colors: list[Color] = strawberry_django.field()

    red = models.Color.objects.create(name="Red")
    yellow = models.Color.objects.create(name="Yellow")

    models.Fruit.objects.create(name="Apple", color=red)
    models.Fruit.objects.create(name="Banana", color=yellow)
    models.Fruit.objects.create(name="Strawberry", color=red)

    schema = strawberry.Schema(query=Query)
    query = """
        query {
          colors {
            name
            fruits {
              name
            }
          }
        }
    """

    result = schema.execute_sync(query)
    assert result.errors is None
    assert result.data == {
        "colors": [
            {
                "name": "Red",
                "fruits": [
                    {"name": "Apple"},
                    {"name": "Strawberry"},
                ],
            },
            {
                "name": "Yellow",
                "fruits": [{"name": "Banana"}],
            },
        ]
    }


@pytest.mark.django_db(transaction=True)
def test_with_sync_permission_and_optimizer(db):
    class AsyncPermission(BasePermission):
        def has_permission(
            self,
            source: Any,
            info: Info,
            **kwargs: Any,
        ) -> bool | Awaitable[bool]:
            return True

    @strawberry_django.type(models.Fruit)
    class Fruit:
        name: strawberry.auto

    @strawberry_django.type(models.Color)
    class Color:
        name: strawberry.auto
        fruits: list[Fruit] = strawberry_django.field(
            permission_classes=[AsyncPermission]
        )

    @strawberry.type(name="Query")
    class Query:
        colors: list[Color] = strawberry_django.field()

    red = models.Color.objects.create(name="Red")
    yellow = models.Color.objects.create(name="Yellow")

    models.Fruit.objects.create(name="Apple", color=red)
    models.Fruit.objects.create(name="Banana", color=yellow)
    models.Fruit.objects.create(name="Strawberry", color=red)

    schema = strawberry.Schema(
        query=Query,
        extensions=[DjangoOptimizerExtension],
    )
    query = """
        query {
          colors {
            name
            fruits {
              name
            }
          }
        }
    """

    result = schema.execute_sync(query)
    assert result.errors is None
    assert result.data == {
        "colors": [
            {
                "name": "Red",
                "fruits": [
                    {"name": "Apple"},
                    {"name": "Strawberry"},
                ],
            },
            {
                "name": "Yellow",
                "fruits": [{"name": "Banana"}],
            },
        ]
    }


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("allowed", [True, False])
async def test_offset_paginated_with_async_permission(db, allowed: bool):
    class AsyncPermission(BasePermission):
        message = "Not allowed."

        async def has_permission(  # type: ignore
            self,
            source: Any,
            info: Info,
            **kwargs: Any,
        ) -> bool | Awaitable[bool]:
            return allowed

    @strawberry_django.type(models.Fruit)
    class Fruit:
        name: strawberry.auto

    @strawberry.type(name="Query")
    class Query:
        fruits: OffsetPaginated[Fruit] = strawberry_django.offset_paginated(
            permission_classes=[AsyncPermission],
        )

    await models.Fruit.objects.acreate(name="Apple")
    await models.Fruit.objects.acreate(name="Banana")
    await models.Fruit.objects.acreate(name="Strawberry")

    schema = strawberry.Schema(query=Query)
    query = """
        query {
          fruits(pagination: { limit: 2, offset: 1 }) {
            totalCount
            results {
              name
            }
          }
        }
    """

    result = await schema.execute(query)
    if not allowed:
        assert result.errors is not None
        assert result.errors[0].message == "Not allowed."
        assert result.data is None
        return

    assert result.errors is None
    assert result.data == {
        "fruits": {
            "totalCount": 3,
            "results": [{"name": "Banana"}, {"name": "Strawberry"}],
        }
    }
