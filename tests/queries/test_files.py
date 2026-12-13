import pytest
import strawberry
from django.db import models
from strawberry import auto

import strawberry_django
from tests import utils


class FileModel(models.Model):
    file = models.FileField(blank=True)
    image = models.ImageField(null=True)


@strawberry_django.type(FileModel)
class File:
    file: auto
    optional_file: strawberry_django.DjangoFileType | None = strawberry_django.field(
        field_name="file",
    )
    image: auto


@strawberry.type
class Query:
    files: list[File] = strawberry_django.field()
    deferred_files: list[File] = strawberry_django.field(
        queryset=FileModel.objects.defer("file", "image"),
    )


@pytest.fixture
def query(db):
    return utils.generate_query(Query)


@pytest.fixture
def instance(mocker):
    mocker.patch(
        "django.core.files.images.ImageFile._get_image_dimensions",
    ).return_value = [
        800,
        600,
    ]
    mocker.patch("os.stat")().st_size = 10
    return FileModel.objects.create(file="file", image="image")


def test_file(query, instance):
    result = query("{ files { file { name size url } } }")
    assert not result.errors
    assert result.data["files"] == [
        {
            "file": {
                "name": "file",
                "size": 10,
                "url": "/file",
            },
        },
    ]


def test_image(query, instance):
    result = query("{ files { image { name size url width height } } }")
    assert not result.errors
    assert result.data["files"] == [
        {
            "image": {
                "name": "image",
                "size": 10,
                "url": "/image",
                "width": 800,
                "height": 600,
            },
        },
    ]


@pytest.mark.parametrize(
    ("filename", "expected"),
    [("", None), ("example.png", {"url": "/example.png"})],
)
def test_deferred_file_fields(query, filename, expected):
    FileModel.objects.create(file=filename, image=filename)
    result = query("{ deferredFiles { optionalFile { url } image { url } } }")

    assert not result.errors
    assert result.data["deferredFiles"] == [
        {"optionalFile": expected, "image": expected}
    ]


def test_required_deferred_file(query):
    FileModel.objects.create()
    result = query("{ deferredFiles { file { url } } }")

    assert result.errors
    assert [error.message for error in result.errors] == [
        "Cannot return null for non-nullable field File.file.",
    ]
