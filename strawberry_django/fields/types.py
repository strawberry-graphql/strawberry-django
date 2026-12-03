import datetime as dt
import decimal
import enum
import inspect
import re
import uuid
from collections.abc import Callable
from json import dumps as json_dumps
from json import loads as json_loads
from types import FunctionType
from typing import (
    TYPE_CHECKING,
    Any,
    Generic,
    TypeVar,
    cast,
)

import strawberry
from django.core.exceptions import FieldDoesNotExist, ImproperlyConfigured
from django.db.models import Field, Model, fields
from django.db.models.fields import files, json, related, reverse_related
from strawberry import UNSET, relay
from strawberry.file_uploads.scalars import Upload
from strawberry.scalars import JSON
from strawberry.schema.types.scalar import DEFAULT_SCALAR_REGISTRY
from strawberry.types.enum import EnumValueDefinition
from strawberry.utils.str_converters import capitalize_first, to_camel_case

from strawberry_django import filters
from strawberry_django.fields import filter_types
from strawberry_django.settings import strawberry_django_settings as django_settings

try:
    from django_choices_field import IntegerChoicesField, TextChoicesField
except ImportError:  # pragma: no cover
    IntegerChoicesField = None
    TextChoicesField = None

try:
    from django.contrib.postgres.fields import ArrayField
except (ImportError, ModuleNotFoundError):  # pragma: no cover
    # ArrayField will not be importable if psycopg2 is not installed
    ArrayField = None

from django.db.models import GeneratedField  # type: ignore

if TYPE_CHECKING:
    from collections.abc import Iterable

    from strawberry_django.type import StrawberryDjangoDefinition

K = TypeVar("K")


@strawberry.type
class DjangoFileType:
    name: str
    path: str
    size: int
    url: str


@strawberry.type
class DjangoImageType(DjangoFileType):
    width: int
    height: int


@strawberry.type
class DjangoGeometryType:
    wkt: str
    ewkt: str
    srid: int | None
    geom_type: str

    @strawberry.field(
        description="The geometry as a GeoJSON object, transformed to EPSG:4326."
    )
    def geojson(self, root: strawberry.Parent[Any]) -> JSON:
        # GeoJSON (RFC 7946) is always in EPSG:4326
        geom = root if root.srid in {None, 4326} else root.transform(4326, clone=True)
        return json_loads(geom.json)


@strawberry.input(
    description="Simplify a geometry before it is output, to reduce its size."
)
class GeometrySimplifyInput:
    tolerance: float = strawberry.field(
        description=(
            "The maximum distance between the original and the simplified "
            "geometry, in the units of the field's SRID (degrees for EPSG:4326)."
        )
    )
    preserve_topology: bool = strawberry.field(
        default=True,
        description=(
            "Keep the geometry valid (e.g. polygons don't self-intersect or "
            "collapse). Disabling it is faster but can return invalid or empty "
            "geometries."
        ),
    )

    def validate(self) -> None:
        if self.tolerance < 0:
            raise ValueError("`tolerance` must be greater than or equal to 0")

    def simplify(self, geom: Any) -> Any:
        if geom is None:
            return None

        if isinstance(geom, list | tuple):
            return [self.simplify(g) for g in geom]

        return geom.simplify(self.tolerance, preserve_topology=self.preserve_topology)


@strawberry.type
class DjangoModelType:
    pk: strawberry.ID


@strawberry.input
class OneToOneInput:
    set: strawberry.ID | None


@strawberry.input
class OneToManyInput:
    set: strawberry.ID | None


@strawberry.input
class ManyToOneInput:
    add: list[strawberry.ID] | None = UNSET
    remove: list[strawberry.ID] | None = UNSET
    set: list[strawberry.ID] | None = UNSET


@strawberry.input
class ManyToManyInput:
    add: list[strawberry.ID] | None = UNSET
    remove: list[strawberry.ID] | None = UNSET
    set: list[strawberry.ID] | None = UNSET


@strawberry.input(
    description="Input of an object that implements the `Node` interface.",
)
class NodeInput:
    id: relay.GlobalID

    def __eq__(self, other: object):
        if not isinstance(other, NodeInput):
            return NotImplemented

        return self.id == other.id

    def __hash__(self):
        return hash((self.__class__, self.id))


@strawberry.input(
    description="Input of an object that implements the `Node` interface.",
)
class NodeInputPartial(NodeInput):
    # FIXME: Without this pyright will not let any class inherit from this and define
    # a field that doesn't contain a default value...
    if TYPE_CHECKING:
        id: relay.GlobalID | None  # type: ignore
    else:
        id: relay.GlobalID | None = UNSET


@strawberry.input(description="Add/remove/set the selected nodes.")
class ListInput(Generic[K]):
    """Add/remove/set the selected nodes.

    Notes
    -----
        To pass data to an intermediate model, type the input in a
        `throught_defaults` key inside the input object.

    """

    # FIXME: Without this pyright will not let any class inheric from this and define
    # a field that doesn't contain a default value...
    if TYPE_CHECKING:
        set: list[K] | None
        add: list[K] | None
        remove: list[K] | None
    else:
        set: list[K] | None = UNSET
        add: list[K] | None = UNSET
        remove: list[K] | None = UNSET

    def __eq__(self, other: object):
        if not isinstance(other, ListInput):
            return NotImplemented

        return self._hash_fields() == other._hash_fields()

    def __hash__(self):
        return hash((self.__class__, *self._hash_fields()))

    def _hash_fields(self):
        return (
            tuple(self.set) if isinstance(self.set, list) else self.set,
            tuple(self.add) if isinstance(self.add, list) else self.add,
            tuple(self.remove) if isinstance(self.remove, list) else self.remove,
        )


@strawberry.type
class OperationMessage:
    """An error that happened while executing an operation."""

    @strawberry.enum(name="OperationMessageKind")
    class Kind(enum.Enum):
        """The kind of the returned message."""

        INFO = "info"
        WARNING = "warning"
        ERROR = "error"
        PERMISSION = "permission"
        VALIDATION = "validation"

    kind: Kind = strawberry.field(description="The kind of this message.")
    message: str = strawberry.field(description="The error message.")
    field: str | None = strawberry.field(
        description=(
            "The field that caused the error, or `null` if it "
            "isn't associated with any particular field."
        ),
        default=None,
    )
    code: str | None = strawberry.field(
        description="The error code, or `null` if no error code was set.",
        default=None,
    )

    def __eq__(self, other: object):
        if not isinstance(other, OperationMessage):
            return NotImplemented

        return (
            self.kind == other.kind
            and self.message == other.message
            and self.field == other.field
            and self.code == other.code
        )

    def __hash__(self):
        return hash((self.__class__, self.kind, self.message, self.field, self.code))


@strawberry.type
class OperationInfo:
    """Multiple messages returned by an operation."""

    messages: list[OperationMessage] = strawberry.field(
        description="List of messages returned by the operation.",
    )

    def __eq__(self, other: object):
        if not isinstance(other, OperationInfo):
            return NotImplemented

        return self.messages == other.messages

    def __hash__(self):
        return hash((self.__class__, *tuple(self.messages)))


field_type_map: dict[
    type[fields.Field]
    | type[related.RelatedField]
    | type[reverse_related.ForeignObjectRel],
    type | FunctionType,
] = {
    fields.AutoField: strawberry.ID,
    fields.BigAutoField: strawberry.ID,
    fields.BigIntegerField: int,
    fields.BooleanField: bool,
    fields.CharField: str,
    fields.DateField: dt.date,
    fields.DateTimeField: dt.datetime,
    fields.DecimalField: decimal.Decimal,
    fields.EmailField: str,
    fields.FilePathField: str,
    fields.FloatField: float,
    fields.GenericIPAddressField: str,
    fields.IntegerField: int,
    fields.PositiveIntegerField: int,
    fields.PositiveSmallIntegerField: int,
    fields.PositiveBigIntegerField: int,
    fields.SlugField: str,
    fields.SmallAutoField: strawberry.ID,
    fields.SmallIntegerField: int,
    fields.TextField: str,
    fields.TimeField: dt.time,
    fields.URLField: str,
    fields.UUIDField: uuid.UUID,
    json.JSONField: JSON,
    files.FileField: DjangoFileType,
    files.ImageField: DjangoImageType,
    related.ForeignKey: DjangoModelType,
    related.ManyToManyField: list[DjangoModelType],
    related.OneToOneField: DjangoModelType,
    reverse_related.ManyToManyRel: list[DjangoModelType],
    reverse_related.ManyToOneRel: list[DjangoModelType],
    reverse_related.OneToOneRel: DjangoModelType,
}

try:
    from django.contrib.gis import geos
    from django.contrib.gis.db import models as geos_fields

except ImproperlyConfigured:
    # If gdal is not available, skip.
    Point = None
    LineString = None
    LinearRing = None
    Polygon = None
    MultiPoint = None
    MultilineString = None
    MultiPolygon = None
    Geometry = None
    geos_field_type_map: dict[type[fields.Field], type] = {}
else:
    # Alias the geos types for backwards compatibility
    Point = geos.Point
    LineString = geos.LineString
    LinearRing = geos.LinearRing
    Polygon = geos.Polygon
    MultiPoint = geos.MultiPoint
    MultiLineString = geos.MultiLineString
    MultiPolygon = geos.MultiPolygon
    Geometry = geos.GEOSGeometry

    _GEOMETRY_INPUT_FORMATS = "WKT, EWKT, HEXEWKB or GeoJSON (string or object)"

    def _parse_geometry(
        geom_class: type[geos.GEOSGeometry],
        from_coordinates: Callable[[Any], geos.GEOSGeometry] | None = None,
    ) -> Callable[[Any], geos.GEOSGeometry]:
        def parse(value: Any) -> geos.GEOSGeometry:
            if isinstance(value, str | dict):
                geom = geos.GEOSGeometry(
                    json_dumps(value) if isinstance(value, dict) else value
                )
                # GeoJSON and WKB have no LinearRing type and represent rings as
                # closed LineStrings
                if geom_class is geos.LinearRing and type(geom) is geos.LineString:
                    geom = geos.LinearRing(geom.coords, srid=geom.srid)
                if not isinstance(geom, geom_class):
                    raise TypeError(
                        f"Expected a {geom_class.__name__} geometry, "
                        f"got {geom.geom_type}"
                    )
                return geom

            if from_coordinates is None:
                raise TypeError(f"Expected {_GEOMETRY_INPUT_FORMATS}")

            return from_coordinates(value)

        return parse

    DEFAULT_SCALAR_REGISTRY.update({
        geos.Point: strawberry.scalar(
            name="Point",
            serialize=lambda v: v.tuple if isinstance(v, geos.Point) else v,
            parse_value=_parse_geometry(geos.Point, geos.Point),
            description=(
                "Represents a point as `(x, y, z)` or `(x, y)`. "
                f"Input also accepts {_GEOMETRY_INPUT_FORMATS}."
            ),
        ),
        geos.LineString: strawberry.scalar(
            name="LineString",
            serialize=lambda v: v.tuple if isinstance(v, geos.LineString) else v,
            parse_value=_parse_geometry(geos.LineString, geos.LineString),
            description=(
                "A geographical line that gets multiple 'x, y' or 'x, y, z'"
                " tuples to form a line. "
                f"Input also accepts {_GEOMETRY_INPUT_FORMATS}."
            ),
        ),
        geos.LinearRing: strawberry.scalar(
            name="LinearRing",
            serialize=lambda v: v.tuple if isinstance(v, geos.LinearRing) else v,
            parse_value=_parse_geometry(geos.LinearRing, geos.LinearRing),
            description=(
                "A geographical line that gets multiple 'x, y' or 'x, y, z' "
                "tuples to form a line. It must be a circle. "
                "E.g. It maps back to itself. "
                f"Input also accepts {_GEOMETRY_INPUT_FORMATS}."
            ),
        ),
        geos.Polygon: strawberry.scalar(
            name="Polygon",
            serialize=lambda v: v.tuple if isinstance(v, geos.Polygon) else v,
            parse_value=_parse_geometry(
                geos.Polygon,
                lambda v: geos.Polygon(*[geos.LinearRing(x) for x in v]),
            ),
            description=(
                "A geographical object that gets 1 or 2 LinearRing objects"
                " as external and internal rings. "
                f"Input also accepts {_GEOMETRY_INPUT_FORMATS}."
            ),
        ),
        geos.MultiPoint: strawberry.scalar(
            name="MultiPoint",
            serialize=lambda v: v.tuple if isinstance(v, geos.MultiPoint) else v,
            parse_value=_parse_geometry(
                geos.MultiPoint,
                lambda v: geos.MultiPoint(*[geos.Point(x) for x in v]),
            ),
            description=(
                "A geographical object that contains multiple Points. "
                f"Input also accepts {_GEOMETRY_INPUT_FORMATS}."
            ),
        ),
        geos.MultiLineString: strawberry.scalar(
            name="MultiLineString",
            serialize=lambda v: v.tuple if isinstance(v, geos.MultiLineString) else v,
            parse_value=_parse_geometry(
                geos.MultiLineString,
                lambda v: geos.MultiLineString(*[geos.LineString(x) for x in v]),
            ),
            description=(
                "A geographical object that contains multiple line strings. "
                f"Input also accepts {_GEOMETRY_INPUT_FORMATS}."
            ),
        ),
        geos.MultiPolygon: strawberry.scalar(
            name="MultiPolygon",
            serialize=lambda v: v.tuple if isinstance(v, geos.MultiPolygon) else v,
            parse_value=_parse_geometry(
                geos.MultiPolygon,
                lambda v: geos.MultiPolygon(*[geos.Polygon(*list(x)) for x in v]),
            ),
            description=(
                "A geographical object that contains multiple polygons. "
                f"Input also accepts {_GEOMETRY_INPUT_FORMATS}."
            ),
        ),
        geos.GEOSGeometry: strawberry.scalar(
            name="Geometry",
            serialize=lambda v: v.tuple if isinstance(v, geos.GEOSGeometry) else v,  # type: ignore[attr-defined]
            parse_value=_parse_geometry(geos.GEOSGeometry),
            description=(
                "An arbitrary geographical object. One of Point, "
                "LineString, LinearRing, Polygon, MultiPoint, "
                "MultiLineString, MultiPolygon. "
                f"Input accepts {_GEOMETRY_INPUT_FORMATS}."
            ),
        ),
    })

    geos_field_type_map = {
        geos_fields.PointField: Point,
        geos_fields.LineStringField: LineString,
        geos_fields.PolygonField: Polygon,
        geos_fields.MultiPointField: MultiPoint,
        geos_fields.MultiLineStringField: MultiLineString,
        geos_fields.MultiPolygonField: MultiPolygon,
        geos_fields.GeometryField: Geometry,
    }
    field_type_map.update({**geos_field_type_map})

# Used for output instead of the geometry scalars, unless USE_GEOMETRY_SCALARS is set
geometry_object_type_map: dict[type[fields.Field], type] = dict.fromkeys(
    geos_field_type_map, DjangoGeometryType
)


input_field_type_map: dict[
    type[fields.Field]
    | type[related.RelatedField]
    | type[reverse_related.ForeignObjectRel],
    type | FunctionType,
] = {
    files.FileField: Upload,
    files.ImageField: Upload,
    related.ForeignKey: OneToManyInput,
    related.ManyToManyField: ManyToManyInput,
    related.OneToOneField: OneToOneInput,
    reverse_related.ManyToManyRel: ManyToManyInput,
    reverse_related.ManyToOneRel: ManyToOneInput,
    reverse_related.OneToOneRel: OneToOneInput,
    # Inputs and filters always use the geometry scalars
    **geos_field_type_map,
}


relay_field_type_map: dict[
    type[fields.Field]
    | type[related.RelatedField]
    | type[reverse_related.ForeignObjectRel],
    type | FunctionType,
] = {
    fields.AutoField: relay.GlobalID,
    fields.BigAutoField: relay.GlobalID,
    related.ForeignKey: relay.Node,
    related.ManyToManyField: list[relay.Node],
    related.OneToOneField: relay.Node,
    reverse_related.ManyToManyRel: list[relay.Node],
    reverse_related.ManyToOneRel: list[relay.Node],
    reverse_related.OneToOneRel: relay.Node,
}


relay_input_field_type_map: dict[
    type[fields.Field]
    | type[related.RelatedField]
    | type[reverse_related.ForeignObjectRel],
    type | FunctionType,
] = {
    related.ForeignKey: NodeInput,
    related.ManyToManyField: ListInput[NodeInput],
    related.OneToOneField: NodeInput,
    reverse_related.ManyToManyRel: ListInput[NodeInput],
    reverse_related.ManyToOneRel: ListInput[NodeInput],
    reverse_related.OneToOneRel: NodeInput,
}


_MISSING: Any = object()


def _get_mapped_type(model_field_type: type, *type_maps: dict[Any, Any]) -> Any:
    """Get the type mapped to a model field class, or to its closest mapped base class.

    This allows subclasses of mapped fields (e.g. a custom `CharField` subclass)
    to be resolved without registering them. The classes in the field's MRO are
    looked up in order, so the most specific mapping always wins. When more than
    one map is given, the earlier ones take precedence for the same class.
    """
    for cls in model_field_type.__mro__:
        for type_map in type_maps:
            mapped = type_map.get(cls, _MISSING)
            if mapped is not _MISSING:
                return mapped

    return NotImplemented


def _resolve_array_field_type(
    model_field: Field,
    type_map: dict[Any, Any] = field_type_map,
):
    assert ArrayField is not None
    if isinstance(model_field, ArrayField):
        return list[_resolve_array_field_type(model_field.base_field, type_map)]

    base_field = _get_mapped_type(type(model_field), type_map)
    if base_field is NotImplemented:
        raise NotImplementedError(
            f"GraphQL type for model field '{model_field}' has not been implemented",
        )

    return base_field


def resolve_model_field_type(
    model_field: Field | reverse_related.ForeignObjectRel,
    django_type: "StrawberryDjangoDefinition",
):
    settings = django_settings()
    # Inputs and filters always use the geometry scalars
    use_geometry_type = (
        not settings["USE_GEOMETRY_SCALARS"] and not django_type.is_input
    )

    # Django choices field
    if (
        TextChoicesField is not None
        and IntegerChoicesField is not None
        and isinstance(
            model_field,
            (TextChoicesField, IntegerChoicesField),
        )
    ):
        field_type = model_field.choices_enum
        enum_def = getattr(field_type, "__strawberry_definition__", None)
        if enum_def is None:
            doc = (
                inspect.cleandoc(field_type.__doc__)
                if settings["TYPE_DESCRIPTION_FROM_MODEL_DOCSTRING"]
                and field_type.__doc__
                else None
            )
            enum_def = strawberry.enum(
                field_type, description=doc
            ).__strawberry_definition__
        field_type = enum_def.wrapped_cls
    # Auto enum
    elif (
        settings["GENERATE_ENUMS_FROM_CHOICES"]
        and isinstance(model_field, Field)
        and getattr(model_field, "choices", None)
        and not isinstance(
            getattr(model_field, "choices", [])[0][0],
            int,
        )  # Exclude IntegerChoices
    ):
        field_type = getattr(model_field, "_strawberry_enum", None)
        if field_type is None:
            meta = model_field.model._meta

            enum_choices = {}
            for c in cast("Iterable[tuple[str | None, str]]", model_field.choices):
                # Skip empty choice (__empty__)
                if not c[0]:
                    continue

                # replace chars not compatible with GraphQL naming convention
                choice_name = re.sub(r"^[^_a-zA-Z]|[^_a-zA-Z0-9]", "_", c[0])
                # use str() to trigger eventual django's gettext_lazy string
                choice_value = EnumValueDefinition(value=c[0], description=str(c[1]))

                while choice_name in enum_choices:
                    choice_name += "_"
                enum_choices[choice_name] = choice_value

            field_type = strawberry.enum(  # type: ignore
                enum.Enum(  # type: ignore
                    "".join(
                        (
                            capitalize_first(to_camel_case(meta.app_label)),
                            str(meta.object_name),
                            capitalize_first(to_camel_case(model_field.name)),
                            "Enum",
                        ),
                    ),
                    enum_choices,
                ),
                description=(
                    f"{meta.verbose_name} | {model_field.verbose_name}"
                    if settings["FIELD_DESCRIPTION_FROM_HELP_TEXT"]
                    else None
                ),
            )
            model_field._strawberry_enum = field_type  # type: ignore
    # Generated fields
    elif isinstance(model_field, GeneratedField):
        field_type = _get_mapped_type(
            type(model_field.output_field),  # type: ignore
            {**field_type_map, **geometry_object_type_map}
            if use_geometry_type
            else field_type_map,
        )
    elif ArrayField is not None and isinstance(model_field, ArrayField):
        field_type = _resolve_array_field_type(
            model_field,
            {**field_type_map, **geometry_object_type_map}
            if use_geometry_type
            else field_type_map,
        )
    # Every other Field possibility
    else:
        force_global_id = settings["MAP_AUTO_ID_AS_GLOBAL_ID"]
        field_type: Any

        if django_type.is_filter and model_field.is_relation:
            field_type = (
                NodeInput
                if force_global_id
                else filters.get_django_model_filter_input_type()
            )
        else:
            type_maps: list[dict[Any, Any]] = []
            if django_type.is_input:
                input_type_map = input_field_type_map
                if force_global_id:
                    input_type_map = {**input_type_map, **relay_input_field_type_map}
                type_maps.append(input_type_map)

            type_map = field_type_map
            if force_global_id:
                type_map = {**type_map, **relay_field_type_map}
            if use_geometry_type:
                type_map = {**type_map, **geometry_object_type_map}
            type_maps.append(type_map)

            field_type = _get_mapped_type(type(model_field), *type_maps)

    if field_type is NotImplemented:
        raise NotImplementedError(
            f"GraphQL type for model field '{model_field}' has not been implemented",
        )

    # TODO: could this be moved into filters.py
    using_old_filters = settings["USE_DEPRECATED_FILTERS"]
    if (
        django_type.is_filter == "lookups"
        and not model_field.is_relation
        and (field_type is not bool or not using_old_filters)
    ):
        if using_old_filters:
            field_type = filters.FilterLookup[field_type]
        else:
            lookup_type: Any = filter_types.type_filter_map.get(
                field_type, filter_types.FilterLookup
            )
            # Concrete lookups (e.g. StrFilterLookup, DateFilterLookup) are not
            # subscriptable; only parametrize when the lookup is still generic.
            field_type = (
                lookup_type[field_type]
                if getattr(lookup_type, "__parameters__", ())
                else lookup_type
            )

    return field_type


def resolve_model_field_name(
    model_field: Field | reverse_related.ForeignObjectRel,
    is_input: bool = False,
    is_filter: bool = False,
    is_fk_id: bool = False,
):
    if isinstance(model_field, reverse_related.ForeignObjectRel):
        return model_field.get_accessor_name()

    if is_fk_id or (is_input and not is_filter):
        return model_field.attname

    return model_field.name


def get_model_field(model: type[Model], field_name: str):
    try:
        return model._meta.get_field(field_name)
    except FieldDoesNotExist as e:
        model_field_names = []

        # we need to iterate through all the fields because reverse relation
        # fields cannot be accessed by get_field method
        for field in model._meta.get_fields():
            model_field_name = resolve_model_field_name(field)
            if field_name == model_field_name:
                return field
            model_field_names.append(model_field_name)

        e.args = (
            "{}, did you mean {}?".format(
                e.args[0],
                ", ".join([f"'{n}'" for n in model_field_names]),
            ),
        )
        raise


def is_optional(
    model_field: Field | reverse_related.ForeignObjectRel,
    is_input: bool,
    partial: bool,
):
    if partial:
        return True

    if not model_field:
        return False

    if is_input:
        if isinstance(model_field, fields.AutoField):
            return True

        if isinstance(model_field, reverse_related.OneToOneRel):
            return model_field.null

        if model_field.many_to_many or model_field.one_to_many:
            return True

        if (
            getattr(model_field, "blank", None)
            or getattr(model_field, "default", None) is not fields.NOT_PROVIDED
        ):
            return True

    if not isinstance(
        model_field,
        (reverse_related.ManyToManyRel, reverse_related.ManyToOneRel),
    ) or isinstance(model_field, reverse_related.OneToOneRel):
        # OneToOneRel is the subclass of ManyToOneRel, so additional check is needed
        return model_field.null

    return False
