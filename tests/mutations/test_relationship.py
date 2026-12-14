"""Test the functionality of CUD relationships.

Foreign key relationships in a GraphQL API context.
It includes tests for one-to-many, many-to-one, and many-to-many relationships.
"""

import pytest
import strawberry

import strawberry_django
from tests import models, utils
from tests.types import Tag


@pytest.fixture
def color(db):
    return models.Color.objects.create(name="red")


@pytest.fixture
def fruit_type(db):
    return models.FruitType.objects.create(name="Berries")


def test_create_one_to_many(mutation, color):
    result = mutation(
        '{ fruit: createFruit(data: { name: "strawberry",'
        " color: { set: 1 } }) { color { name } } }",
    )
    assert not result.errors
    assert result.data["fruit"] == {"color": {"name": color.name}}


def test_update_one_to_many(mutation, fruit, color):
    result = mutation(
        "{ fruits: updateFruits(data: { color: { set: 1 } }, filters: {}) { color { name } } }",
    )
    assert not result.errors
    assert result.data["fruits"] == [{"color": {"name": color.name}}]

    result = mutation(
        "{ fruits: updateFruits(data: { color: { set: null } }, filters: {}) { color { name } } }",
    )
    assert not result.errors
    assert result.data["fruits"] == [{"color": None}]


def test_patch_one_to_many(mutation, fruit, color, django_assert_max_num_queries):
    # Issue 487: At maximum, 11 queries are expected to be executed:
    # 6x SAVEPOINT, 4x SELECT, 1x UPDATE
    with django_assert_max_num_queries(12):
        result = mutation(
            '{ fruits: updateFruits(filters: { id: { exact: "1"} }, '
            "data: { color: { set: 1 } }) { color { name } } }",
        )
    assert not result.errors
    assert result.data["fruits"] == [{"color": {"name": color.name}}]


def test_update_many_to_one(mutation, fruit, color):
    result = mutation(
        "{ colors: updateColors(data: { fruits: { add: [1] } }) { fruits { name } } }",
    )
    assert not result.errors
    assert result.data["colors"] == [{"fruits": [{"name": fruit.name}]}]

    result = mutation(
        "{ colors: updateColors(data: { fruits: { remove: [1] } }) { fruits { name"
        " } } }",
    )
    assert not result.errors
    assert result.data["colors"] == [{"fruits": []}]

    result = mutation(
        "{ colors: updateColors(data: { fruits: { set: [1] } }) { fruits { name } } }",
    )
    assert not result.errors
    assert result.data["colors"] == [{"fruits": [{"name": fruit.name}]}]

    result = mutation(
        "{ colors: updateColors(data: { fruits: { set: [] } }) { fruits { name } } }",
    )
    assert not result.errors
    assert result.data["colors"] == [{"fruits": []}]


def test_create_many_to_many(mutation, fruit):
    result = mutation(
        '{ types: createFruitType(data: { name: "Berries",'
        " fruits: { set: [1] } }) { fruits { name } } }",
    )
    assert not result.errors
    assert result.data["types"] == {"fruits": [{"name": fruit.name}]}


def test_update_many_to_many(mutation, fruit, fruit_type):
    result = mutation(
        "{ types: updateFruitTypes(data: { fruits: { add: [1] } }) { fruits { name"
        " } } }",
    )
    assert not result.errors
    assert result.data["types"] == [{"fruits": [{"name": fruit.name}]}]

    result = mutation(
        "{ types: updateFruitTypes(data: { fruits: { remove: [1] } })"
        " { fruits { name } } }",
    )
    assert not result.errors
    assert result.data["types"] == [{"fruits": []}]

    result = mutation(
        "{ types: updateFruitTypes(data: { fruits: { set: [1] } }) { fruits { name"
        " } } }",
    )
    assert not result.errors
    assert result.data["types"] == [{"fruits": [{"name": fruit.name}]}]

    result = mutation(
        "{ types: updateFruitTypes(data: { fruits: { set: [] } }) { fruits { name"
        " } } }",
    )
    assert not result.errors
    assert result.data["types"] == [{"fruits": []}]


@pytest.fixture
def tag_mutation(db):
    @strawberry_django.input(models.Group)
    class GroupInput(strawberry_django.NodeInputPartial):
        name: strawberry.auto

    @strawberry_django.partial(models.User)
    class UserInput:
        id: strawberry.auto
        name: strawberry.auto
        group: GroupInput | None

    @strawberry_django.partial(models.Tag)
    class TagInput:
        id: strawberry.auto
        name: strawberry.auto
        user: UserInput | None

    @strawberry_django.partial(models.Tag)
    class TagLinkInput:
        id: strawberry.auto
        user: strawberry_django.OneToOneInput

    @strawberry.type
    class Mutation:
        link_user: Tag = strawberry_django.mutations.update(TagLinkInput, key_attr="id")
        create_tag: Tag = strawberry_django.mutations.create(TagInput)
        update_tag: Tag = strawberry_django.mutations.update(TagInput, key_attr="id")
        create_without_validation: Tag = strawberry_django.mutations.create(
            TagInput, full_clean=False
        )

    return utils.generate_query(mutation=Mutation)


def test_create_reverse_one_to_one(tag_mutation):
    result = tag_mutation(
        """mutation {
          createTag(data: {name: "staff", user: {name: "Ada", group: {name: "editors"}}}) {
            name
            user { name group { name } }
          }
        }
        """
    )
    assert not result.errors
    assert result.data == {
        "createTag": {
            "name": "staff",
            "user": {"name": "Ada", "group": {"name": "editors"}},
        }
    }

    user = models.User.objects.select_related("group").get(tag__name="staff")
    assert user.group
    assert user.group.name == "editors"


def test_update_reverse_one_to_one(tag_mutation, tag):
    query = """mutation Update($data: TagInput!) {
        updateTag(data: $data) { user { id name } }
      }
    """
    data = {"id": str(tag.pk), "user": {"name": "Ada"}}
    result = tag_mutation(query, {"data": data})
    assert not result.errors
    user = models.User.objects.get(tag=tag)
    assert result.data == {"updateTag": {"user": {"id": str(user.pk), "name": "Ada"}}}

    data["user"] = {"name": "Grace"}
    result = tag_mutation(query, {"data": data})
    assert not result.errors
    assert result.data == {"updateTag": {"user": {"id": str(user.pk), "name": "Grace"}}}


def test_link_reverse_one_to_one(tag_mutation, tag):
    user = models.User.objects.create(name="Ada")
    result = tag_mutation(
        """mutation Update($data: TagInput!) {
          updateTag(data: $data) { user { id name } }
        }
        """,
        {"data": {"id": str(tag.pk), "user": {"id": str(user.pk), "name": "Grace"}}},
    )
    assert not result.errors
    assert result.data == {"updateTag": {"user": {"id": str(user.pk), "name": "Grace"}}}
    user.refresh_from_db()
    assert user.tag == tag


def test_empty_reverse_one_to_one_update(tag_mutation, tag):
    result = tag_mutation(
        "mutation Link($data: TagLinkInput!) { linkUser(data: $data) { id } }",
        {"data": {"id": str(tag.pk), "user": {"set": None}}},
    )
    assert not result.errors
    assert result.data == {"linkUser": {"id": str(tag.pk)}}
    assert not models.User.objects.filter(tag=tag).exists()


def test_invalid_reverse_one_to_one_rolls_back_parent(tag_mutation):
    result = tag_mutation(
        'mutation { createTag(data: {name: "staff", user: {name: ""}}) { id } }'
    )
    assert result.errors
    assert "This field cannot be blank." in result.errors[0].message
    assert not models.Tag.objects.exists()
    assert not models.User.objects.exists()


def test_reverse_one_to_one_respects_full_clean(tag_mutation):
    result = tag_mutation(
        'mutation { createWithoutValidation(data: {name: "staff", user: {name: ""}}) { user { name } } }'
    )
    assert not result.errors
    assert result.data == {"createWithoutValidation": {"user": {"name": ""}}}


def test_link_reverse_one_to_one_validates_existing_user(tag_mutation, tag):
    old_tag = models.Tag.objects.create(name="old")
    user = models.User.objects.create(name="", tag=old_tag)
    query = """mutation Link($data: TagLinkInput!) {
        linkUser(data: $data) { user { id } }
    }"""
    data = {"id": str(tag.pk), "user": {"set": str(user.pk)}}
    result = tag_mutation(query, {"data": data})
    assert result.errors
    assert "This field cannot be blank." in result.errors[0].message
    user.refresh_from_db()
    assert user.tag == old_tag

    user.name = "Ada"
    user.save()
    result = tag_mutation(query, {"data": data})
    assert not result.errors
    assert result.data == {"linkUser": {"user": {"id": str(user.pk)}}}
    user.refresh_from_db()
    assert user.tag == tag


def test_link_reverse_one_to_one_to_occupied_parent(tag_mutation, tag):
    current = models.User.objects.create(name="Ada", tag=tag)
    old_tag = models.Tag.objects.create(name="old")
    other = models.User.objects.create(name="Grace", tag=old_tag)
    result = tag_mutation(
        "mutation Link($data: TagLinkInput!) { linkUser(data: $data) { id } }",
        {"data": {"id": str(tag.pk), "user": {"set": str(other.pk)}}},
    )
    assert result.errors
    current.refresh_from_db()
    other.refresh_from_db()
    assert current.tag == tag
    assert other.tag == old_tag
