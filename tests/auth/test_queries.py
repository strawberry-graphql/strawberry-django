import pytest
import strawberry
from asgiref.sync import async_to_sync
from django.conf import settings
from django.contrib import auth as django_auth
from django.contrib.auth.models import Group
from django.db.models import Count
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
