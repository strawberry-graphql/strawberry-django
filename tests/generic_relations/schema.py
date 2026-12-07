from typing import Annotated

import strawberry
from django.db.models import Count

import strawberry_django
from strawberry_django.optimizer import DjangoOptimizerExtension

from .models import (
    Activity,
    Article,
    Author,
    FeaturedArticle,
    Notification,
    Photo,
    Post,
)


@strawberry_django.type(Author)
class AuthorType:
    name: strawberry.auto
    activities: list["ActivityType"]
    activity_count: int = strawberry_django.field(annotate=Count("activities"))


@strawberry_django.interface(Post)
class PostType:
    title: strawberry.auto
    author: AuthorType


@strawberry_django.type(Article)
class ArticleType(PostType):
    body: strawberry.auto


@strawberry_django.type(FeaturedArticle)
class FeaturedArticleType(PostType):
    body: strawberry.auto


@strawberry_django.type(Photo)
class PhotoType(PostType):
    url: strawberry.auto


ActivityTarget = Annotated[
    ArticleType | PhotoType | AuthorType,
    strawberry.union("ActivityTarget"),
]


@strawberry_django.type(Activity)
class ActivityType:
    verb: strawberry.auto
    actor: AuthorType
    target: ActivityTarget | None


@strawberry_django.type(Activity, name="PostActivityType")
class PostActivityType:
    verb: strawberry.auto
    target: PostType | None


@strawberry_django.type(Notification)
class NotificationType:
    message: strawberry.auto
    activity: ActivityType
    target: ActivityTarget | None = strawberry_django.field(
        field_name="activity__target"
    )


@strawberry.type
class Query:
    activities: list[ActivityType] = strawberry_django.field()
    post_activities: list[PostActivityType] = strawberry_django.field()
    authors: list[AuthorType] = strawberry_django.field()
    featured_articles: list[FeaturedArticleType] = strawberry_django.field()
    notifications: list[NotificationType] = strawberry_django.field()


schema = strawberry.Schema(query=Query, extensions=[DjangoOptimizerExtension])
