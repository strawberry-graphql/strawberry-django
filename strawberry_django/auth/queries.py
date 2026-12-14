from __future__ import annotations

import copy
from typing import TYPE_CHECKING

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db.models import Model, Prefetch, prefetch_related_objects
from django.db.models.constants import LOOKUP_SEP
from strawberry.types import Info

import strawberry_django
from strawberry_django.optimizer import optimizer

from .utils import get_current_user

if TYPE_CHECKING:
    from strawberry_django.utils.typing import UserType


def resolve_current_user(info: Info) -> UserType:
    user = get_current_user(info)

    if not getattr(user, "is_authenticated", False):
        raise ValidationError("User is not logged in.")

    return user


def _resolve_optimized_user(info: Info) -> UserType:
    user = resolve_current_user(info)
    extension = optimizer.get()
    if not extension or not isinstance(user, Model) or user._state.adding:
        return user

    queryset = extension.optimize(user._meta.base_manager.using(user._state.db), info)
    annotations = queryset.query.annotation_select  # type: ignore
    fetch_user = bool(annotations or queryset.query.select_related)
    prefetches = queryset._prefetch_related_lookups  # type: ignore
    if not fetch_user and not prefetches:
        return user

    # Keep request attributes and isolate the caches for each selection of this field.
    result = copy.copy(user)
    if prefetches:
        prefetched = getattr(user, "_prefetched_objects_cache", {}).copy()
        result._prefetched_objects_cache = prefetched  # type: ignore
        for lookup in prefetches:
            if isinstance(lookup, Prefetch):
                name, as_attr = lookup.get_current_to_attr(0)
                if as_attr:
                    vars(result).pop(name, None)
            else:
                name = lookup.partition(LOOKUP_SEP)[0]
            prefetched.pop(name, None)
            result._state.fields_cache.pop(name, None)  # type: ignore

    if fetch_user:
        try:
            row = queryset.prefetch_related(None).get(pk=user.pk)
        except ObjectDoesNotExist as exc:
            raise ValidationError("User is not logged in.") from exc
        for name in result.get_deferred_fields() - row.get_deferred_fields():
            setattr(result, name, getattr(row, name))
        for name in annotations:
            setattr(result, name, getattr(row, name))
        result._state.fields_cache.update(row._state.fields_cache)  # type: ignore

    if prefetches:
        prefetch_related_objects([result], *prefetches)

    return result


def current_user():
    return strawberry_django.field(resolver=_resolve_optimized_user)
