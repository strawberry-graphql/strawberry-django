import pytest
import strawberry
from django.contrib.contenttypes.models import ContentType
from django.db.models import Prefetch

import strawberry_django
from strawberry_django.optimizer import (
    DjangoOptimizerExtension,
    _sentinel,  # ruff: ignore[import-private-name]
)
from strawberry_django.utils.inspect import merge_prefetches
from strawberry_django.utils.typing import GenericPrefetch
from tests.utils import assert_num_queries

from .models import (
    Activity,
    Article,
    Author,
    FeaturedArticle,
    Notification,
    Photo,
)
from .schema import ActivityType, AuthorType, schema


@pytest.fixture
def activities():
    # The content types are retrieved for each model the related objects can be of.
    # Cache them, as django does after the first time, to make query counts stable.
    ContentType.objects.get_for_models(Article, Author, Photo)

    alice = Author.objects.create(name="Alice")
    bob = Author.objects.create(name="Bob")
    article = Article.objects.create(title="Article", body="Body", author=alice)
    photo = Photo.objects.create(
        title="Photo",
        url="https://example.com/photo.png",
        author=bob,
    )
    return [
        Activity.objects.create(verb="wrote", actor=alice, target=article),
        Activity.objects.create(verb="shot", actor=bob, target=photo),
        Activity.objects.create(verb="followed", actor=alice, target=bob),
        Activity.objects.create(verb="joined", actor=bob),
    ]


ACTIVITIES_QUERY = """\
query {
  activities {
    verb
    actor { name }
    target {
      __typename
      ... on ArticleType { title body author { name } }
      ... on PhotoType { title url author { name } }
      ... on AuthorType { name }
    }
  }
}
"""

ACTIVITIES_RESULT = {
    "activities": [
        {
            "verb": "wrote",
            "actor": {"name": "Alice"},
            "target": {
                "__typename": "ArticleType",
                "title": "Article",
                "body": "Body",
                "author": {"name": "Alice"},
            },
        },
        {
            "verb": "shot",
            "actor": {"name": "Bob"},
            "target": {
                "__typename": "PhotoType",
                "title": "Photo",
                "url": "https://example.com/photo.png",
                "author": {"name": "Bob"},
            },
        },
        {
            "verb": "followed",
            "actor": {"name": "Alice"},
            "target": {"__typename": "AuthorType", "name": "Bob"},
        },
        {"verb": "joined", "actor": {"name": "Bob"}, "target": None},
    ]
}


@pytest.mark.django_db(transaction=True)
def test_generic_foreign_key(activities):
    # activities, articles, photos and authors
    with assert_num_queries(4) as ctx:
        result = schema.execute_sync(ACTIVITIES_QUERY)

    assert not result.errors
    assert result.data == ACTIVITIES_RESULT

    # The content type and the object id are selected with the activities, and the
    # authors of the posts are selected with them
    activities_sql, articles_sql, photos_sql, _authors_sql = (
        q["sql"] for q in ctx.captured_queries
    )
    assert '"target_type_id"' in activities_sql
    assert '"target_id"' in activities_sql
    assert "JOIN" in articles_sql
    assert "JOIN" in photos_sql


@pytest.mark.django_db(transaction=True)
def test_generic_foreign_key_without_optimizer(activities):
    with DjangoOptimizerExtension.disabled():
        result = schema.execute_sync(ACTIVITIES_QUERY)

    assert not result.errors
    assert result.data == ACTIVITIES_RESULT


@pytest.mark.django_db(transaction=True)
async def test_generic_foreign_key_async(activities):
    result = await schema.execute(ACTIVITIES_QUERY)

    assert not result.errors
    assert result.data == ACTIVITIES_RESULT


@pytest.mark.django_db(transaction=True)
def test_generic_foreign_key_interface(activities):
    # Remove the activities whose targets don't implement PostType
    Activity.objects.exclude(verb__in=["wrote", "shot"]).delete()

    query = """\
    query {
      postActivities {
        verb
        target {
          __typename
          title
          author { name }
          ... on ArticleType { body }
          ... on PhotoType { url }
        }
      }
    }
    """

    # activities, articles and photos. FeaturedArticleType is skipped, as the
    # generic foreign key retrieves the concrete model of proxy models.
    with assert_num_queries(3):
        result = schema.execute_sync(query)

    assert not result.errors
    assert result.data == {
        "postActivities": [
            {
                "verb": "wrote",
                "target": {
                    "__typename": "ArticleType",
                    "title": "Article",
                    "author": {"name": "Alice"},
                    "body": "Body",
                },
            },
            {
                "verb": "shot",
                "target": {
                    "__typename": "PhotoType",
                    "title": "Photo",
                    "author": {"name": "Bob"},
                    "url": "https://example.com/photo.png",
                },
            },
        ]
    }


@pytest.mark.django_db(transaction=True)
def test_generic_foreign_key_through_foreign_key(activities):
    for activity in activities[:3]:
        Notification.objects.create(message=f"New {activity.verb}", activity=activity)

    query = """\
    query {
      notifications {
        message
        activity {
          target {
            ... on ArticleType { title }
            ... on PhotoType { url }
            ... on AuthorType { name }
          }
        }
      }
    }
    """

    # notifications with their activities, articles, photos and authors
    with assert_num_queries(4) as ctx:
        result = schema.execute_sync(query)

    # Only the selected fields of the related objects are retrieved
    _notifications_sql, articles_sql, photos_sql, _authors_sql = (
        q["sql"] for q in ctx.captured_queries
    )
    assert '"title"' in articles_sql
    assert '"body"' not in articles_sql
    assert '"url"' in photos_sql
    assert '"title"' not in photos_sql

    assert not result.errors
    assert result.data == {
        "notifications": [
            {"message": "New wrote", "activity": {"target": {"title": "Article"}}},
            {
                "message": "New shot",
                "activity": {"target": {"url": "https://example.com/photo.png"}},
            },
            {"message": "New followed", "activity": {"target": {"name": "Bob"}}},
        ]
    }


@pytest.mark.django_db(transaction=True)
def test_generic_foreign_key_in_prefetched_relation(activities):
    query = """\
    query {
      authors {
        name
        activities {
          verb
          target {
            ... on ArticleType { title }
            ... on PhotoType { url }
            ... on AuthorType { name }
          }
        }
      }
    }
    """

    # authors, activities, articles, photos and authors
    with assert_num_queries(5):
        result = schema.execute_sync(query)

    assert not result.errors
    assert result.data == {
        "authors": [
            {
                "name": "Alice",
                "activities": [
                    {"verb": "wrote", "target": {"title": "Article"}},
                    {"verb": "followed", "target": {"name": "Bob"}},
                ],
            },
            {
                "name": "Bob",
                "activities": [
                    {
                        "verb": "shot",
                        "target": {"url": "https://example.com/photo.png"},
                    },
                    {"verb": "joined", "target": None},
                ],
            },
        ]
    }


@pytest.mark.django_db(transaction=True)
def test_generic_foreign_key_with_nested_relation(activities):
    query = """\
    query {
      activities {
        verb
        target {
          ... on AuthorType {
            name
            activities { verb }
          }
        }
      }
    }
    """

    # activities, articles, photos, authors and the activities of the authors
    with assert_num_queries(5):
        result = schema.execute_sync(query)

    assert not result.errors
    assert result.data == {
        "activities": [
            {"verb": "wrote", "target": {}},
            {"verb": "shot", "target": {}},
            {
                "verb": "followed",
                "target": {
                    "name": "Bob",
                    "activities": [{"verb": "shot"}, {"verb": "joined"}],
                },
            },
            {"verb": "joined", "target": None},
        ]
    }


@pytest.mark.django_db(transaction=True)
def test_generic_foreign_key_with_annotation(activities):
    query = """\
    query {
      activities {
        target {
          ... on AuthorType { name activityCount }
        }
      }
    }
    """

    # activities, articles, photos and authors with their activity count
    with assert_num_queries(4) as ctx:
        result = schema.execute_sync(query)

    assert not result.errors
    assert result.data == {
        "activities": [
            {"target": {}},
            {"target": {}},
            {"target": {"name": "Bob", "activityCount": 2}},
            {"target": None},
        ]
    }
    assert "COUNT(" in ctx.captured_queries[3]["sql"]


@pytest.mark.django_db(transaction=True)
def test_generic_foreign_key_keeps_custom_querysets(activities):
    photos = Photo.objects.select_related("author").exclude(title="Photo")
    photos_query = str(photos.query)

    @strawberry.type
    class Query:
        @strawberry_django.field
        @staticmethod
        def activities() -> list[ActivityType]:
            return Activity.objects.prefetch_related(  # type: ignore
                GenericPrefetch("target", [photos]),
            )

    query = """\
    query {
      activities {
        target {
          ... on ArticleType { title }
          ... on PhotoType { url author { name } }
          ... on AuthorType { name }
        }
      }
    }
    """

    # activities, articles, photos and authors
    with assert_num_queries(4) as ctx:
        result = strawberry.Schema(
            query=Query,
            extensions=[DjangoOptimizerExtension],
        ).execute_sync(query)

    assert not result.errors
    # The photo is filtered out by the custom queryset
    assert result.data == {
        "activities": [
            {"target": {"title": "Article"}},
            {"target": None},
            {"target": {"name": "Bob"}},
            {"target": None},
        ]
    }
    # The custom queryset is used as it is, and optimized ones for the other models
    _activities_sql, articles_sql, photos_sql, _authors_sql = (
        q["sql"] for q in ctx.captured_queries
    )
    assert '"body"' not in articles_sql
    assert '"title"' in photos_sql
    assert str(photos.query) == photos_query


@pytest.mark.django_db(transaction=True)
def test_generic_foreign_key_keeps_custom_proxy_querysets(activities):
    @strawberry.type
    class Query:
        @strawberry_django.field
        @staticmethod
        def activities() -> list[ActivityType]:
            return Activity.objects.prefetch_related(  # type: ignore
                GenericPrefetch("target", [FeaturedArticle.objects.all()]),
            )

    query = """\
    query {
      activities {
        target {
          ... on ArticleType { title }
          ... on PhotoType { url }
        }
      }
    }
    """

    proxy_schema = strawberry.Schema(
        query=Query,
        extensions=[DjangoOptimizerExtension],
    )
    # activities, featured articles, photos and authors
    with assert_num_queries(4):
        result = proxy_schema.execute_sync(query)

    # The proxy queryset shares the content type of articles, so it replaces the
    # optimized queryset of articles instead of being added along with it, which
    # django doesn't allow
    assert not result.errors
    with DjangoOptimizerExtension.disabled():
        expected = proxy_schema.execute_sync(query)
    assert not expected.errors
    assert result.data == expected.data


@pytest.mark.django_db(transaction=True)
def test_generic_foreign_key_keeps_nested_custom_querysets(activities):
    @strawberry.type
    class Query:
        @strawberry_django.field
        @staticmethod
        def authors() -> list[AuthorType]:
            return Author.objects.prefetch_related(  # type: ignore
                Prefetch(
                    "activities",
                    Activity.objects.prefetch_related(
                        GenericPrefetch(
                            "target",
                            [Photo.objects.exclude(title="Photo")],
                        ),
                    ),
                ),
            )

    query = """\
    query {
      authors {
        activities {
          target {
            ... on ArticleType { title }
            ... on PhotoType { url }
          }
        }
      }
    }
    """

    # authors, activities, articles, photos and authors
    with assert_num_queries(5):
        result = strawberry.Schema(
            query=Query,
            extensions=[DjangoOptimizerExtension],
        ).execute_sync(query)

    assert not result.errors
    # The photo is filtered out by the custom queryset
    assert result.data == {
        "authors": [
            {"activities": [{"target": {"title": "Article"}}, {"target": {}}]},
            {"activities": [{"target": None}, {"target": None}]},
        ]
    }


@pytest.mark.django_db(transaction=True)
def test_generic_foreign_key_with_prefetch_related_lookup(activities):
    photos = Photo.objects.only("url")

    @strawberry.type
    class Query:
        @strawberry_django.field
        @staticmethod
        def activities() -> list[ActivityType]:
            return Activity.objects.prefetch_related(  # type: ignore
                "target",
                GenericPrefetch("target", [photos]),
            )

    query = """\
    query {
      activities {
        target {
          ... on ArticleType { title }
          ... on PhotoType { url }
        }
      }
    }
    """

    # activities, articles, photos and authors
    with assert_num_queries(4) as ctx:
        result = strawberry.Schema(
            query=Query,
            extensions=[DjangoOptimizerExtension],
        ).execute_sync(query)

    assert not result.errors
    assert result.data == {
        "activities": [
            {"target": {"title": "Article"}},
            {"target": {"url": "https://example.com/photo.png"}},
            {"target": {}},
            {"target": None},
        ]
    }
    # Prefetching the whole objects disables `only` for them, without modifying the
    # custom querysets
    _activities_sql, articles_sql, photos_sql, _authors_sql = (
        q["sql"] for q in ctx.captured_queries
    )
    assert '"body"' in articles_sql
    assert '"title"' in photos_sql
    assert photos.query.deferred_loading == (frozenset({"url"}), False)


def test_merge_generic_prefetches():
    articles = Article.objects.only("title")
    photos = Photo.objects.only("url")

    merged = merge_prefetches(
        GenericPrefetch("target", [articles, photos]),
        GenericPrefetch(
            "target", [Article.objects.only("body").select_related("author")]
        ),
    )

    assert isinstance(merged, GenericPrefetch)
    assert merged.prefetch_to == "target"
    merged_articles, merged_photos = merged.querysets
    assert merged_photos is photos
    assert merged_articles is not None
    assert merged_articles.query.deferred_loading == (
        frozenset({"title", "body"}),
        False,
    )
    assert merged_articles.query.select_related == {"author": {}}
    # The querysets are merged into a copy
    assert articles.query.deferred_loading == (frozenset({"title"}), False)
    assert articles.query.select_related is False


def test_merge_generic_prefetch_with_prefetch():
    articles = Article.objects.all()
    photos = Photo.objects.all()

    merged = merge_prefetches(
        Prefetch("target", articles, to_attr="prefetched_target"),
        GenericPrefetch("target", [photos], to_attr="prefetched_target"),
    )

    assert isinstance(merged, GenericPrefetch)
    assert merged.prefetch_to == "prefetched_target"
    assert merged.querysets == [articles, photos]


def test_merge_optimized_generic_prefetch_with_custom_one():
    featured_articles = FeaturedArticle.objects.filter(title="Article")
    custom = GenericPrefetch("target", [featured_articles])
    articles = Article.objects.only("title")
    photos = Photo.objects.only("url")
    optimized = GenericPrefetch("target", [articles, photos])
    optimized._optimizer_sentinel = _sentinel  # type: ignore

    merged = merge_prefetches(optimized, custom, allow_unsafe_ops=True)

    # The custom querysets are kept as they are, and the optimized ones are used for
    # the other models. The articles share their content type with the proxy model.
    assert isinstance(merged, GenericPrefetch)
    assert merged.querysets == [featured_articles, photos]
    assert optimized.querysets == [articles, photos]


@pytest.mark.django_db(transaction=True)
def test_generic_foreign_key_with_field_name_traversal(activities):
    for activity in activities[:3]:
        Notification.objects.create(message=f"New {activity.verb}", activity=activity)

    query = """\
    query {
      notifications {
        message
        target {
          ... on ArticleType { title }
          ... on PhotoType { url }
          ... on AuthorType { name }
        }
      }
    }
    """

    # notifications with their activities, articles, photos and authors
    with assert_num_queries(4) as ctx:
        result = schema.execute_sync(query)

    # The activities are selected along with the notifications
    assert "JOIN" in ctx.captured_queries[0]["sql"]
    assert not result.errors
    assert result.data == {
        "notifications": [
            {"message": "New wrote", "target": {"title": "Article"}},
            {"message": "New shot", "target": {"url": "https://example.com/photo.png"}},
            {"message": "New followed", "target": {"name": "Bob"}},
        ]
    }
