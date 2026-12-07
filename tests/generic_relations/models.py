from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models


class Author(models.Model):
    name = models.CharField(max_length=50)


class Post(models.Model):
    title = models.CharField(max_length=50)
    author = models.ForeignKey(
        Author,
        on_delete=models.CASCADE,
        related_name="%(class)ss",
    )

    class Meta:
        abstract = True


class Article(Post):
    body = models.TextField()


class FeaturedArticle(Article):
    class Meta:  # pyright: ignore [reportIncompatibleVariableOverride]
        proxy = True


class Photo(Post):
    url = models.URLField()


class Activity(models.Model):
    verb = models.CharField(max_length=50)
    actor = models.ForeignKey(
        Author,
        on_delete=models.CASCADE,
        related_name="activities",
    )
    target_type = models.ForeignKey(
        ContentType,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="+",
    )
    target_id = models.PositiveIntegerField(null=True, blank=True)
    target = GenericForeignKey("target_type", "target_id")


class Notification(models.Model):
    message = models.CharField(max_length=50)
    activity = models.ForeignKey(
        Activity,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
