import functools
import inspect
from collections.abc import Callable, Iterable
from typing import (
    Literal,
    TypeVar,
    cast,
    overload,
)

import strawberry
from asgiref.sync import sync_to_async
from django.db import models
from strawberry import relay
from strawberry.relay.exceptions import NodeIDAnnotationError
from strawberry.types import get_object_definition
from strawberry.types.info import Info
from strawberry.utils.await_maybe import AwaitableOrValue

from strawberry_django.queryset import run_type_get_queryset
from strawberry_django.resolvers import django_getattr, django_resolver
from strawberry_django.utils.typing import (
    WithStrawberryDjangoObjectDefinition,
    get_django_definition,
    unwrap_type,
)

_T = TypeVar("_T")
_M = TypeVar("_M", bound=models.Model)


def resolve_edge_class(connection: type[relay.Connection]) -> type[relay.Edge]:
    type_def = get_object_definition(connection, strict=True)
    field_def = type_def.get_field("edges")
    assert field_def

    return cast(
        "type[relay.Edge]",
        unwrap_type(field_def.resolve_type(type_definition=type_def)),
    )


__all__ = [
    "resolve_model_id",
    "resolve_model_id_attr",
    "resolve_model_node",
    "resolve_model_nodes",
]


def get_node_caster(origin: type | None) -> Callable[[_T], _T]:
    if origin is None:
        return lambda node: node

    return functools.partial(strawberry.cast, origin)


@overload
def resolve_model_nodes(
    source: type[WithStrawberryDjangoObjectDefinition] | type[relay.Node] | type[_M],
    *,
    info: Info | None = None,
    node_ids: Iterable[str | relay.GlobalID],
    required: Literal[True],
    filter_perms: bool = False,
) -> AwaitableOrValue[Iterable[_M]]: ...


@overload
def resolve_model_nodes(
    source: type[WithStrawberryDjangoObjectDefinition] | type[relay.Node] | type[_M],
    *,
    info: Info | None = None,
    node_ids: None = None,
    required: Literal[True],
    filter_perms: bool = False,
) -> AwaitableOrValue[models.QuerySet[_M]]: ...


@overload
def resolve_model_nodes(
    source: type[WithStrawberryDjangoObjectDefinition] | type[relay.Node] | type[_M],
    *,
    info: Info | None = None,
    node_ids: Iterable[str | relay.GlobalID],
    required: Literal[False],
    filter_perms: bool = False,
) -> AwaitableOrValue[Iterable[_M | None]]: ...


@overload
def resolve_model_nodes(
    source: type[WithStrawberryDjangoObjectDefinition] | type[relay.Node] | type[_M],
    *,
    info: Info | None = None,
    node_ids: None = None,
    required: Literal[False],
    filter_perms: bool = False,
) -> AwaitableOrValue[models.QuerySet[_M] | None]: ...


@overload
def resolve_model_nodes(
    source: type[WithStrawberryDjangoObjectDefinition] | type[relay.Node] | type[_M],
    *,
    info: Info | None = None,
    node_ids: Iterable[str | relay.GlobalID] | None = None,
    required: bool = False,
    filter_perms: bool = False,
) -> AwaitableOrValue[
    Iterable[_M] | models.QuerySet[_M] | Iterable[_M | None] | None
]: ...


def resolve_model_nodes(
    source,
    *,
    info=None,
    node_ids=None,
    required=False,
    filter_perms=False,
) -> AwaitableOrValue[Iterable[_M] | models.QuerySet[_M] | Iterable[_M | None] | None]:
    """Resolve model nodes, ensuring those are prefetched in a sync context.

    Args:
    ----
        source:
            The source model or the model type that implements the `Node` interface
        info:
            Optional gql execution info. Make sure to always provide this or
            otherwise, the queryset cannot be optimized in case DjangoOptimizerExtension
            is enabled. This will also be used for `is_awaitable` check.
        node_ids:
            Optional filter by those node_ids instead of retrieving everything
        required:
            If `True`, all `node_ids` requested must exist. If they don't,
            an error must be raised. If `False`, missing nodes should be
            returned as `None`. It only makes sense when passing a list of
            `node_ids`, otherwise it will should ignored.

    Returns:
    -------
        The resolved queryset, already prefetched from the database

    """
    from strawberry_django import optimizer  # avoid circular import
    from strawberry_django.permissions import filter_with_perms

    if issubclass(source, models.Model):
        origin = None
    else:
        origin = source
        django_type = get_django_definition(source, strict=True)
        source = cast("type[_M]", django_type.model)

    id_attr = cast("relay.Node", origin).resolve_id_attr()

    extra_args = {}
    if info is not None:
        # Connection will filter the results when its is being resolved.
        # We don't want to fetch everything before it does that
        return_type = unwrap_type(info.return_type)
        if isinstance(return_type, type) and issubclass(return_type, relay.Connection):
            extra_args["qs_hook"] = lambda qs: qs

    # The type's get_queryset is allowed to touch the database, so the whole
    # queryset building must run in a sync context, not just the final fetch
    def resolve_nodes():
        qs = cast("models.QuerySet[_M]", source._default_manager.all())
        qs = run_type_get_queryset(qs, origin, info)

        if node_ids is not None:
            qs = qs.filter(
                **{
                    f"{id_attr}__in": [
                        i.node_id if isinstance(i, relay.GlobalID) else i
                        for i in node_ids
                    ],
                },
            )

        if info is not None:
            if filter_perms:
                qs = filter_with_perms(qs, info)

            ext = optimizer.optimizer.get()
            if ext is not None:
                # If optimizer extension is enabled, optimize this queryset
                qs = ext.optimize(qs, info=info)

        return qs

    retval = django_resolver(resolve_nodes, **extra_args)()
    if not node_ids:
        return retval

    def map_results(results: models.QuerySet[_M]) -> list[_M]:
        node_caster = get_node_caster(origin)
        results_map = {str(getattr(obj, id_attr)): node_caster(obj) for obj in results}
        retval: list[_M | None] = []
        for node_id in node_ids:
            if required:
                retval.append(results_map[str(node_id)])
            else:
                retval.append(results_map.get(str(node_id)))

        return retval  # type: ignore

    if inspect.isawaitable(retval):

        async def async_resolver():
            return await sync_to_async(map_results)(await retval)

        return async_resolver()

    return map_results(retval)


@overload
def resolve_model_node(
    source: type[WithStrawberryDjangoObjectDefinition] | type[relay.Node] | type[_M],
    node_id: str | relay.GlobalID,
    *,
    info: Info | None = ...,
    required: Literal[False] = ...,
    filter_perms: bool = False,
) -> AwaitableOrValue[_M | None]: ...


@overload
def resolve_model_node(
    source: type[WithStrawberryDjangoObjectDefinition] | type[relay.Node] | type[_M],
    node_id: str | relay.GlobalID,
    *,
    info: Info | None = ...,
    required: Literal[True],
    filter_perms: bool = False,
) -> AwaitableOrValue[_M]: ...


def resolve_model_node(
    source,
    node_id,
    *,
    info: Info | None = None,
    required=False,
    filter_perms=False,
):
    """Resolve model nodes, ensuring it is retrieved in a sync context.

    Args:
    ----
        source:
            The source model or the model type that implements the `Node` interface
        node_id:
            The node it to retrieve the model from
        info:
            Optional gql execution info. Make sure to always provide this or
            otherwise, the queryset cannot be optimized in case DjangoOptimizerExtension
            is enabled. This will also be used for `is_awaitable` check.
        required:
            If the return value is required to exist. If true, `qs.get()` will be
            used, which might raise `model.DoesNotExist` error if the node doesn't
            exist. Otherwise, `qs.first()` will be used, which might return None.

    Returns:
    -------
        The resolved node, already prefetched from the database

    """
    from strawberry_django import optimizer  # avoid circular import
    from strawberry_django.permissions import filter_with_perms

    if issubclass(source, models.Model):
        origin = None
    else:
        origin = source
        django_type = get_django_definition(source, strict=True)
        source = cast("type[models.Model]", django_type.model)

    if isinstance(node_id, relay.GlobalID):
        node_id = node_id.node_id

    id_attr = cast("relay.Node", origin).resolve_id_attr()

    # The type's get_queryset is allowed to touch the database, so the whole
    # queryset building must run in a sync context, not just the final fetch
    def resolve_node():
        qs = source._default_manager.all()
        qs = run_type_get_queryset(qs, origin, info)

        qs = qs.filter(**{id_attr: node_id})

        if info is not None:
            if filter_perms:
                qs = filter_with_perms(qs, info)

            ext = optimizer.optimizer.get()
            if ext is not None:
                # If optimizer extension is enabled, optimize this queryset
                qs = ext.optimize(qs, info=info)

        node_caster = get_node_caster(origin)
        return node_caster(qs.get() if required else qs.first())

    return django_resolver(resolve_node)()


def resolve_model_id_attr(source: type) -> str:
    """Resolve the name of the model attribute holding the node id.

    This is a pure annotation scan, so it never touches the database.

    Args:
    ----
        source:
            The source model type that implements the `Node` interface

    Returns:
    -------
        The resolved id attr

    """
    try:
        id_attr = super(source, source).resolve_id_attr()  # type: ignore
    except NodeIDAnnotationError:
        id_attr = "pk"

    return id_attr


def resolve_model_id(
    source: type[WithStrawberryDjangoObjectDefinition] | type[relay.Node] | type[_M],
    root: models.Model,
    *,
    info: Info | None = None,
) -> AwaitableOrValue[str]:
    """Resolve the model id, reading it off the in-memory instance.

    The pk is read directly from the instance's ``__dict__``, so the common case
    stays synchronous. Only a deferred id field falls back to ``django_getattr``,
    which bridges the resulting database read to the current sync/async context.

    Args:
    ----
        source:
            The source model or the model type that implements the `Node` interface
        root:
            The source model object.

    Returns:
    -------
        The resolved object id

    """
    id_attr = cast("relay.Node", source).resolve_id_attr()

    assert isinstance(root, models.Model)
    if id_attr == "pk":
        pk = root.__class__._meta.pk
        assert pk
        id_attr = pk.attname

    assert id_attr
    try:
        # Prefer to retrieve this from the cache
        return str(root.__dict__[id_attr])
    except KeyError:
        return django_getattr(root, id_attr)
