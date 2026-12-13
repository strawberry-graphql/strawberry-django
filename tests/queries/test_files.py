import pytest
import strawberry
from django.db import models
from strawberry import auto

import strawberry_django
from tests import utils


class FileModel(models.Model):
    file = models.FileField(null=True)
    image = models.ImageField(null=True)


@strawberry_django.type(FileModel)
class File:
    file: auto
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
    result = query("{ deferredFiles { file { url } image { url } } }")

    assert not result.errors
    assert result.data["deferredFiles"] == [{"file": expected, "image": expected}]
