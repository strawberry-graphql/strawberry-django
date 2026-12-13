import copy
import pathlib
import sys
from typing import Annotated

import strawberry
from pytest_snapshot.plugin import Snapshot
from strawberry.annotation import StrawberryAnnotation
from strawberry.types.field import UNRESOLVED
from strawberry.types.lazy_type import LazyType

import strawberry_django
from strawberry_django.fields.field import StrawberryDjangoField
from strawberry_django.relay import DjangoListConnection

from .a import AuthorConnection, AuthorType
from .b import BookConnection, BookType

SNAPSHOTS_DIR = pathlib.Path(__file__).parent / "snapshots"


def test_lazy_type_annotations_in_schema(snapshot: Snapshot):
    @strawberry.type
    class Query:
        books_conn: BookConnection = strawberry_django.connection()
        books_conn2: DjangoListConnection[BookType] = strawberry_django.connection()
        authors_conn: AuthorConnection = strawberry_django.connection()
        authors_conn2: DjangoListConnection[AuthorType] = strawberry_django.connection()

    schema = strawberry.Schema(query=Query)
    snapshot.assert_match(str(schema), "authors_and_books_schema.gql")


def test_repeated_lazy_field_resolution(monkeypatch, mocker):
    module = sys.modules[__name__]
    author_type = AuthorType
    monkeypatch.delattr(module, "AuthorType")
    field = StrawberryDjangoField(
        type_annotation=StrawberryAnnotation(
            list[Annotated["AuthorType", strawberry.lazy(__name__)]] | None
        )
    )
    assert field.resolve_type() is UNRESOLVED
    monkeypatch.setattr(module, "AuthorType", author_type, raising=False)
    resolve = mocker.spy(LazyType, "resolve_type")
    resolved = field.resolve_type()
    assert resolved is not UNRESOLVED
    assert field.resolve_type() is resolved
    assert resolve.call_count == 1

    field.type_annotation = StrawberryAnnotation(
        Annotated["BookType", strawberry.lazy(__name__)]
    )
    assert field.resolve_type() is not UNRESOLVED
    assert field.django_type is BookType
    assert resolve.call_count == 2

    assert copy.copy(field).django_type is BookType
    assert resolve.call_count == 3
