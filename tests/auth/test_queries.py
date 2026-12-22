import pytest
import strawberry
from asgiref.sync import async_to_sync
from django.conf import settings
from django.contrib import auth as django_auth
from django.contrib.auth.models import Group
from django.db.models import Count, Prefetch, prefetch_related_objects
from django.utils.functional import SimpleLazyObject

import strawberry_django
from strawberry_django import auth
from strawberry_django.optimizer import DjangoOptimizerExtension
from tests import utils

from .test_mutations import User


@strawberry.type
class Query:
    current_user: User | None = auth.current_user()  # type: ignore


@pytest.fixture(params=[False, True])
def query(db, request):
    return utils.generate_query(Query, enable_optimizer=request.param)


def test_current_user(query, user, context, django_assert_num_queries):
    django_auth.login(
        context.request,
        user,
        backend=settings.AUTHENTICATION_BACKENDS[0],
    )

    with django_assert_num_queries(0):
        result = query("{ currentUser { username } }", context_value=context)
    assert not result.errors
    assert result.data == {"currentUser": {"username": "user"}}


def test_current_user_not_logged_in(query, user, context):
    result = query("{ currentUser { username } }", context_value=context)
    assert result.errors
    assert result.data == {"currentUser": None}


@pytest.mark.parametrize("is_async", [False, True])
@pytest.mark.parametrize("with_count", [False, True])
def test_current_user_annotations(
    user, context, is_async, with_count, django_assert_num_queries
):
    @strawberry_django.type(Group)
    class GroupType:
        name: strawberry.auto
        member_count: int = strawberry_django.field(annotate=Count("user"))

    @strawberry_django.type(django_auth.get_user_model())
    class UserType:
        username: strawberry.auto
        groups: list[GroupType]
        group_count: int = strawberry_django.field(annotate=Count("groups"))

        @strawberry.field
        def display_name(self) -> str:
            return self.session_name  # type: ignore

    @strawberry.type
    class Query:
        current_user: UserType = auth.current_user()  # type: ignore

    group = Group.objects.create(name="editors")
    user.groups.add(group)
    user.username = "request user"
    user.session_name = "editor"
    context.request.user = SimpleLazyObject(lambda: user)
    schema = strawberry.Schema(query=Query, extensions=[DjangoOptimizerExtension])
    execute = async_to_sync(schema.execute) if is_async else schema.execute_sync

    count_field = "groupCount" if with_count else ""
    with django_assert_num_queries(2 if with_count else 1):
        result = execute(
            f"{{ currentUser {{ username displayName {count_field} groups {{ name memberCount }} }} }}",
            context_value=context,
        )

    assert not result.errors
    assert result.data == {
        "currentUser": {
            "username": "request user",
            "displayName": "editor",
            **({"groupCount": 1} if with_count else {}),
            "groups": [{"name": "editors", "memberCount": 1}],
        }
    }
    assert not hasattr(user, "group_count")
    assert not getattr(user, "_prefetched_objects_cache", {})


def test_current_user_cached_relation(user, context):
    from django.db.models.functions import Upper

    from tests.projects.models import Role, UserAssignedRole

    @strawberry_django.type(UserAssignedRole)
    class Assignment:
        role_name: str = strawberry_django.field(annotate=Upper("role__name"))

    @strawberry_django.type(django_auth.get_user_model())
    class UserType:
        assigned_role: Assignment

    @strawberry.type
    class Query:
        current_user: UserType = auth.current_user()  # type: ignore

    role = Role.objects.create(name="editor")
    assignment = UserAssignedRole.objects.create(user=user, role=role)
    context.request.user = user
    assert user.assigned_role is assignment

    schema = strawberry.Schema(query=Query, extensions=[DjangoOptimizerExtension])
    result = schema.execute_sync(
        "{ currentUser { assignedRole { roleName } } }", context_value=context
    )
    assert not result.errors
    assert result.data == {"currentUser": {"assignedRole": {"roleName": "EDITOR"}}}
    assert user.assigned_role is assignment


def test_current_user_deferred_fields(user, context, django_assert_num_queries):
    model = django_auth.get_user_model()

    @strawberry_django.type(model)
    class UserType:
        username: strawberry.auto
        group_count: int = strawberry_django.field(annotate=Count("groups"))

    @strawberry.type
    class Query:
        me: UserType = auth.current_user()  # type: ignore

    context.request.user = model.objects.only("pk").get(pk=user.pk)
    schema = strawberry.Schema(query=Query, extensions=[DjangoOptimizerExtension])
    with django_assert_num_queries(1):
        result = schema.execute_sync(
            "{ me { username groupCount } }", context_value=context
        )

    assert not result.errors
    assert result.data == {"me": {"username": user.username, "groupCount": 0}}
    assert "username" in context.request.user.get_deferred_fields()


@pytest.mark.parametrize("to_attr", [None, "cached_groups"])
def test_current_user_refreshes_prefetch_hint(
    user, context, django_assert_num_queries, to_attr
):
    lookup = Prefetch("groups", to_attr=to_attr) if to_attr else "groups"

    @strawberry_django.type(django_auth.get_user_model())
    class UserType:
        @strawberry_django.field(prefetch_related=[lookup])
        def group_names(self) -> list[str]:
            groups = self.cached_groups if to_attr else self.groups.all()  # type: ignore
            return [group.name for group in groups]

    @strawberry.type
    class Query:
        me: UserType = auth.current_user()  # type: ignore

    group = Group.objects.create(name="editors")
    user.groups.add(group)
    prefetch_related_objects([user], lookup)
    Group.objects.filter(pk=group.pk).update(name="reviewers")
    context.request.user = user

    schema = strawberry.Schema(query=Query, extensions=[DjangoOptimizerExtension])
    with django_assert_num_queries(1):
        result = schema.execute_sync("{ me { groupNames } }", context_value=context)
    assert not result.errors
    assert result.data == {"me": {"groupNames": ["reviewers"]}}
    with django_assert_num_queries(0):
        cached = user.cached_groups if to_attr else user.groups.all()
        assert [group.name for group in cached] == ["editors"]


def test_current_user_deleted_before_annotation_lookup(user, context):
    model = django_auth.get_user_model()

    @strawberry_django.type(model)
    class UserType:
        group_count: int = strawberry_django.field(annotate=Count("groups"))

    @strawberry.type
    class Query:
        me: UserType | None = auth.current_user()  # type: ignore

    context.request.user = user
    model.objects.filter(pk=user.pk).delete()
    schema = strawberry.Schema(query=Query, extensions=[DjangoOptimizerExtension])
    result = schema.execute_sync("{ me { groupCount } }", context_value=context)
    assert result.data == {"me": None}
    assert result.errors
    assert "User is not logged in." in result.errors[0].message


@pytest.mark.parametrize("nested_prefetch", [False, True])
def test_current_user_nested_filter(
    user, context, django_assert_num_queries, nested_prefetch
):
    @strawberry_django.filter_type(Group)
    class GroupFilter:
        name: strawberry.auto

    @strawberry_django.type(Group, filters=GroupFilter)
    class GroupType:
        name: strawberry.auto

    @strawberry_django.type(django_auth.get_user_model())
    class UserType:
        groups: list[GroupType]

    @strawberry.type
    class Query:
        me: UserType = auth.current_user()  # type: ignore

    user.groups.add(
        Group.objects.create(name="editors"), Group.objects.create(name="readers")
    )
    context.request.user = user
    schema = strawberry.Schema(
        query=Query,
        extensions=[
            lambda: DjangoOptimizerExtension(
                enable_nested_relations_prefetch=nested_prefetch
            )
        ],
    )
    with django_assert_num_queries(1 if nested_prefetch else 2):
        result = schema.execute_sync(
            '{ me { groups(filters: {name: "editors"}) { name } } }',
            context_value=context,
        )
    assert not result.errors
    assert result.data == {"me": {"groups": [{"name": "editors"}]}}
