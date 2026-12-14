CHANGELOG
=========

0.99.4 - 2026-12-14
-------------------

Django fields reuse successful lazy type lookups during schema construction. This reduces startup work for schemas with many related types.

This release was contributed by [@hzshashwat](https://github.com/hzshashwat) in [#1014](https://github.com/strawberry-graphql/strawberry-django/pull/1014)

0.99.3 - 2026-12-13
-------------------

Return `null` for empty `FileField` and `ImageField` values when the queryset defers those fields.

This release was contributed by [@hzshashwat](https://github.com/hzshashwat) in [#1010](https://github.com/strawberry-graphql/strawberry-django/pull/1010)

0.99.2 - 2026-12-07
-------------------

Fixed `DjangoListConnection.total_count` returning an incorrect count on `DISTINCT` querysets by bypassing the `_strawberry_total_count` window annotation when `distinct` is enabled.

This release was contributed by [@ghanashyam03](https://github.com/ghanashyam03) in [#1007](https://github.com/strawberry-graphql/strawberry-django/pull/1007)

0.99.1 - 2026-12-06
-------------------

Fix `offset_paginated()` fields failing to build the schema when an async-only extension, such as a
permission with an async `has_permission`, is added to them.

This release was contributed by [@nabeelbaghoor](https://github.com/nabeelbaghoor) in [#1006](https://github.com/strawberry-graphql/strawberry-django/pull/1006)

0.99.0 - 2026-11-28
-------------------

Add a `queryset` argument to `strawberry_django.field`, `strawberry_django.connection` and
`strawberry_django.offset_paginated`, to retrieve the objects of a query from a custom queryset
instead of the model's default manager:

```python
@strawberry.type
class Query:
    available_fruits: list[Fruit] = strawberry_django.field(
        queryset=models.Fruit.objects.filter(available=True),
    )
    available_fruits_connection: DjangoListConnection[Fruit] = (
        strawberry_django.connection(
            queryset=models.Fruit.objects.filter(available=True),
        )
    )
```

The type's `get_queryset`, permissions, filters, ordering, pagination and the optimizer are applied on
top of it, and a copy of it is used for each request. Fields of model types and fields with a resolver
can't define a `queryset`.

This release was contributed by [@officialasishkumar](https://github.com/officialasishkumar) in [#999](https://github.com/strawberry-graphql/strawberry-django/pull/999)

0.98.0 - 2026-11-28
-------------------

Add a `with_global_perms` argument to `HasSourcePerm` and `HasRetvalPerm`, mirroring the `accept_global_perms` option
of django-guardian's `get_objects_for_user`.

By default, a user with a global (model-level) permission passes object permission checks for every object, as
before. With `with_global_perms=False`, only the permissions assigned for the objects themselves (e.g. through
django-guardian, directly or through the user's groups) are considered, both when checking a single object and
when filtering lists, connections and paginated results.

```python
@strawberry.type
class Query:
    projects: list[ProjectType] = strawberry_django.field(
        extensions=[HasRetvalPerm("projects.view_project", with_global_perms=False)],
    )
```

`strawberry_django.utils.query.filter_for_user` also accepts the new argument.

This release was contributed by [@officialasishkumar](https://github.com/officialasishkumar) in [#992](https://github.com/strawberry-graphql/strawberry-django/pull/992)

0.97.0 - 2026-11-22
-------------------

`strawberry.auto` now resolves subclasses of mapped model fields to the type of their closest mapped base
class, instead of raising `NotImplementedError`. Custom fields like the ones below no longer need to be
added to `field_type_map`:

```python
class LowercaseCharField(models.CharField): ...


class MyAutoField(models.BigAutoField): ...


class MyModel(models.Model):
    id = MyAutoField(primary_key=True)  # resolves to `ID`
    name = LowercaseCharField(max_length=50)  # resolves to `str`
```

This applies to types, inputs, filters, `ArrayField` base fields and `GeneratedField` output fields.
An entry for the subclass itself in `field_type_map` still takes precedence.

This release was contributed by [@officialasishkumar](https://github.com/officialasishkumar) in [#995](https://github.com/strawberry-graphql/strawberry-django/pull/995)

0.96.5 - 2026-11-22
-------------------

Fix custom order methods that take a `sequence` argument failing with an `AssertionError`
when the legacy `order` argument is given through a variable, and every time they are used
in an `order_type` (through the `ordering` argument). They now receive an empty sequence in
those cases.

This release was contributed by [@officialasishkumar](https://github.com/officialasishkumar) in [#989](https://github.com/strawberry-graphql/strawberry-django/pull/989)

0.96.4 - 2026-11-22
-------------------

Isolate `perm_context` during queryset optimization so a parent field's `HasRetvalPerm` does not leak into nested relation prefetch querysets (preventing cross-app `ValueError` errors in mutations and node queries, as well as same-app permission misapplication and early `is_safe` marking).

This release was contributed by [@duhanguler](https://github.com/duhanguler) in [#1001](https://github.com/strawberry-graphql/strawberry-django/pull/1001)

0.96.3 - 2026-11-09
-------------------

Preserve existing annotations on model-utils inheritance querysets when Strawberry Django adds optimizer annotations.

This release was contributed by [@patrykgawinek](https://github.com/patrykgawinek) in [#987](https://github.com/strawberry-graphql/strawberry-django/pull/987)

0.96.2 - 2026-11-09
-------------------

Fix the debug toolbar middleware crashing with `TypeError: list indices must be integers or slices, not str` when batching is enabled. A batched response is a JSON array, and the middleware now adds the `debugToolbar` data to each result in it.

This release was contributed by [@wolfgang-aura](https://github.com/wolfgang-aura) in [#971](https://github.com/strawberry-graphql/strawberry-django/pull/971)

0.96.1 - 2026-11-07
-------------------

Fix the auto-generated federation `resolve_reference` ignoring scalar mappings. When an entity is resolved through `_entities`, key fields typed with a custom scalar (including `StrawberryConfig.scalar_map` overrides) now go through that scalar's `parse_value`, and enum keys are converted to their value before the model lookup.

This release was contributed by [@bellini666](https://github.com/bellini666) in [#984](https://github.com/strawberry-graphql/strawberry-django/pull/984)

0.96.0 - 2026-11-07
-------------------

**BREAKING CHANGE**: `auto` GeoDjango geometry fields are now output as a `DjangoGeometryType` object instead of coordinate arrays. Inputs and filters are unchanged.

`DjangoGeometryType` has `wkt`, `ewkt`, `srid`, `geomType` and `geojson`. `geojson` is a GeoJSON object, always in `EPSG:4326` as required by RFC 7946:

```graphql
query {
  locations {
    point {
      wkt
      geojson
    }
  }
}
```

```json
{
  "point": {
    "wkt": "POINT (2.2945 48.8584)",
    "geojson": { "type": "Point", "coordinates": [2.2945, 48.8584] }
  }
}
```

### Migrating

Queries that selected a geometry field directly (e.g. `point`) now need a selection (e.g. `point { geojson }`). The coordinates that used to be returned are now in `geojson.coordinates`, in `EPSG:4326`. `geojson` is a `JSON` scalar, so read `coordinates` from it on the client.

To keep the previous coordinate output:

- for every geometry field, set `STRAWBERRY_DJANGO = {"USE_GEOMETRY_SCALARS": True}`;
- for some fields only, annotate them with the geos type (e.g. `area: Polygon | None`) instead of `auto`, to migrate clients field by field.

This release was contributed by [@shmoon-kr](https://github.com/shmoon-kr) in [#973](https://github.com/strawberry-graphql/strawberry-django/pull/973)

0.95.0 - 2026-11-07
-------------------

Fix `DjangoOptimizerExtension` not optimizing querysets when executing subscription events, which caused N+1
queries for the same types that were optimized in queries and mutations.

This release was contributed by [@officialasishkumar](https://github.com/officialasishkumar) in [#983](https://github.com/strawberry-graphql/strawberry-django/pull/983)

Additional contributors: [@bellini666](https://github.com/bellini666)

0.94.0 - 2026-11-05
-------------------

Add a `required` argument to `strawberry_django.filter_field`, to make custom filter methods required in the
schema. By default they are optional, as before.

```python
@strawberry_django.filter_type(models.Fruit)
class FruitFilter:
    @strawberry_django.filter_field(required=True)
    def search(self, value: str, prefix: str) -> Q:
        return Q(**{f"{prefix}name__icontains": value})
```

```graphql
input FruitFilter {
  search: String!
  ...
}
```

This release was contributed by [@officialasishkumar](https://github.com/officialasishkumar) in [#980](https://github.com/strawberry-graphql/strawberry-django/pull/980)

0.93.1 - 2026-11-05
-------------------

Fix the `m2m_changed` signal not being sent when adding objects to a many-to-many relation with `set` in
mutations. The relations are now added through the related manager instead of saving the intermediate rows
directly, including when `through_defaults` are given. Existing relations only have their intermediate row
updated when new `through_defaults` are given for them.

This release was contributed by [@officialasishkumar](https://github.com/officialasishkumar) in [#979](https://github.com/strawberry-graphql/strawberry-django/pull/979)

0.93.0 - 2026-10-10
-------------------

Filter and order methods, declared with `@strawberry_django.filter_field` or `@strawberry_django.order_field`, no longer use Strawberry's field resolver. The method is now stored in the field's `filter_order_resolver` attribute instead of `base_resolver`, as input fields aren't resolved. This prepares for Strawberry raising an error for input types with fields that have resolvers (strawberry-graphql/strawberry#4682).

Code that reads `base_resolver` on these fields should use `filter_order_resolver` instead.

strawberry-graphql 0.330.3 or newer is now required, as class and static methods used as filter or order methods are bound with Strawberry's `StrawberryResolver.bind`, like Strawberry does for resolvers.

This release was contributed by [@patrick91](https://github.com/patrick91) in [#972](https://github.com/strawberry-graphql/strawberry-django/pull/972)

Additional contributors: [@pre-commit-ci[bot]](https://github.com/pre-commit-ci[bot])

0.92.3 - 2026-10-05
-------------------

Fix a regression from 0.92.0: in async execution, prefetched list fields went through Django's `QuerySet.__aiter__`, which hops to a thread even for cached results. This could split DataLoader batches of child resolvers into extra queries.

This release was contributed by [@bellini666](https://github.com/bellini666) in [#969](https://github.com/strawberry-graphql/strawberry-django/pull/969)

0.92.2 - 2026-10-05
-------------------

Fix the optimizer ignoring fragments on connection edge types when a node is exposed through both a
`DjangoCursorConnection` and a `DjangoListConnection` (N+1). The optimizer now takes the edge type from the
connection's `edges` field instead of guessing it from the node name.

This release was contributed by [@kermox](https://github.com/kermox) in [#968](https://github.com/strawberry-graphql/strawberry-django/pull/968)

0.92.1 - 2026-10-04
-------------------

Reuse a single helper to resolve connection edge types and reduce duplication in relay connection handling logic.

This release was contributed by [@bellini666](https://github.com/bellini666) in [#966](https://github.com/strawberry-graphql/strawberry-django/pull/966)

0.92.0 - 2026-10-01
-------------------

Require `strawberry-graphql>=0.328.0`, which requires `graphql-core>=3.3.0`.

- Removed `strawberry_django.utils.IS_GQL_32` and `IS_GQL_33`.
- `StrawberryDjangoField.get_result` returns an unevaluated `QuerySet` for list fields. graphql-core fetches it while completing the list, using `async for` in async execution.
- Removed the `StrawberryDjangoField.disable_fetch_list_results` attribute.

See Strawberry's [0.328.0 breaking changes](https://strawberry.rocks/docs/breaking-changes/0.328.0) for the graphql-core 3.3 changes to error messages and schema printing.

This release was contributed by [@bellini666](https://github.com/bellini666) in [#965](https://github.com/strawberry-graphql/strawberry-django/pull/965)

0.91.0 - 2026-10-01
-------------------

All GeoDjango geometry scalars now accept WKT, EWKT, HEXEWKB and GeoJSON (as a string or an object) as input.

Before, the geometry-specific scalars (`Point`, `LineString`, `LinearRing`, `Polygon`, `MultiPoint`, `MultiLineString` and `MultiPolygon`) only accepted coordinate arrays, and the `Geometry` scalar, also used by the spatial filter lookups, only accepted strings. Coordinate arrays keep working, so this is not a breaking change.

```graphql
mutation {
  createLocation(
    data: {
      point: "SRID=4326;POINT(2.2945 48.8584)"
      area: {
        type: "Polygon"
        coordinates: [[[0, 0], [0, 10], [10, 10], [10, 0], [0, 0]]]
      }
    }
  ) {
    id
  }
}
```

The geometry type must match the scalar (e.g. a `Point` doesn't accept a `POLYGON`), and geometries with a different SRID are transformed to the field's SRID.

This release was contributed by [@shmoon-kr](https://github.com/shmoon-kr) in [#963](https://github.com/strawberry-graphql/strawberry-django/pull/963)

Additional contributors: [@pre-commit-ci[bot]](https://github.com/pre-commit-ci[bot])

0.90.1 - 2026-09-30
-------------------

Fix an N+1 query regression when a field declares a `prefetch_related` hint and its resolver returns the prefetched related manager's queryset, for example:

```python
@strawberry_django.type(Author)
class AuthorType:
    @strawberry_django.field(prefetch_related=["books"])
    def books(self) -> list[BookType]:
        return self.books.all()
```

If the related model had no default `Meta.ordering`, the deterministic ordering added in 0.57.0 applied `.order_by("pk")` to the already evaluated queryset. That threw away the prefetched results and ran one extra query per parent. Querysets that have already been evaluated are no longer re-ordered.

This release was contributed by [@kymckay](https://github.com/kymckay) in [#964](https://github.com/strawberry-graphql/strawberry-django/pull/964)

Additional contributors: [@cursoragent](https://github.com/cursoragent)

0.90.0 - 2026-09-26
-------------------

Add `GeometryFilterLookup`, which adds spatial lookups to the filters of GeoDjango geometry fields.

When GeoDjango is installed, filters created with `lookups=True` use `GeometryFilterLookup` for geometry fields (`PointField`, `PolygonField`, `GeometryField`, etc.). It includes `exact`, `isNull` and the spatial lookups supported by every GeoDjango backend: `contains`, `disjoint`, `equals`, `intersects`, `overlaps`, `touches` and `within`.

```python
@strawberry_django.filter_type(models.Place, lookups=True)
class PlaceFilter:
    location: auto
```

```graphql
query {
  places(
    filters: { location: { within: "POLYGON((0 0, 0 10, 10 10, 10 0, 0 0))" } }
  ) {
    id
  }
}
```

This release was contributed by [@shmoon-kr](https://github.com/shmoon-kr) in [#960](https://github.com/strawberry-graphql/strawberry-django/pull/960)

0.89.2 - 2026-09-13
-------------------

Fix nullable connections (e.g. when guarded by a permission extension) eagerly
fetching the entire table before the connection applied its pagination. The
return type is now unwrapped from `StrawberryOptional`/other containers so the
queryset evaluation stays deferred and the connection can apply a `LIMIT`.

This release was contributed by [@rcybulski1122012](https://github.com/rcybulski1122012) in [#953](https://github.com/strawberry-graphql/strawberry-django/pull/953)

0.89.1 - 2026-09-13
-------------------

Permission extensions are now fully compatible with `strawberry-graphql >= 0.326.0`, which enforces strict type uniqueness for custom schema directives during schema construction.

Previously, `DjangoPermissionExtension.schema_directive` created a new anonymous `AutoDirective` class on every extension instantiation without caching it on the underlying class.
When the same permission extension (e.g. `IsSuperuser()`, `IsAuthenticated()`, or custom subclasses) was attached to multiple fields, Strawberry raised a `ValueError` reporting duplicate directive definitions for the same directive name.

The generated `AutoDirective` class is now cached on `self.__class__` via `__dict__.get()`:

```python
@functools.cached_property
def schema_directive(self) -> object:
    key = "__strawberry_directive_type__"
    directive_class = self.__class__.__dict__.get(key)

    if directive_class is None:

        @schema_directive(
            name=self.__class__.__name__,
            locations=self.SCHEMA_DIRECTIVE_LOCATIONS,
            description=self.SCHEMA_DIRECTIVE_DESCRIPTION,
            repeatable=True,
        )
        class AutoDirective: ...

        directive_class = AutoDirective
        setattr(self.__class__, key, directive_class)

    return directive_class()
```

This ensures a single, reusable schema directive type is created per extension class, eliminating duplicate directive collisions while preserving full isolation across subclasses and maintaining backward compatibility with older Strawberry versions.

This release was contributed by [@daudln](https://github.com/daudln) in [#951](https://github.com/strawberry-graphql/strawberry-django/pull/951)

Additional contributors: [@bellini666](https://github.com/bellini666), [@Copilot](https://github.com/Copilot), [@pre-commit-ci[bot]](https://github.com/pre-commit-ci[bot])

0.89.0 - 2026-09-08
-------------------

Require Strawberry GraphQL 0.322.2 or newer, which fixes Relay pagination when combining `first` with `before`. Update compatibility tests for the corrected pagination behavior and make schema comparisons independent of top-level definition order.

Update GraphQL-core 3.3 compatibility for the 3.3.0rc0 execution API, preserving resolve-info context and adapting fragment and variable values used by the query optimizer.

This release was contributed by [@patrick91](https://github.com/patrick91) in [#955](https://github.com/strawberry-graphql/strawberry-django/pull/955)

Additional contributors: [@pre-commit-ci[bot]](https://github.com/pre-commit-ci[bot])

0.88.1 - 2026-09-07
-------------------

Permission extensions are now fully compatible with `strawberry-graphql >= 0.326.0`, which enforces strict type uniqueness for custom schema directives during schema construction.

Previously, `DjangoPermissionExtension.schema_directive` created a new anonymous `AutoDirective` class on every extension instantiation without caching it on the underlying class.
When the same permission extension (e.g. `IsSuperuser()`, `IsAuthenticated()`, or custom subclasses) was attached to multiple fields, Strawberry raised a `ValueError` reporting duplicate directive definitions for the same directive name.

The generated `AutoDirective` class is now cached on `self.__class__` via `__dict__.get()`:

```python
@functools.cached_property
def schema_directive(self) -> object:
    key = "__strawberry_directive_type__"
    directive_class = self.__class__.__dict__.get(key)

    if directive_class is None:

        @schema_directive(
            name=self.__class__.__name__,
            locations=self.SCHEMA_DIRECTIVE_LOCATIONS,
            description=self.SCHEMA_DIRECTIVE_DESCRIPTION,
            repeatable=True,
        )
        class AutoDirective: ...

        directive_class = AutoDirective
        setattr(self.__class__, key, directive_class)

    return directive_class()
```

This ensures a single, reusable schema directive type is created per extension class, eliminating duplicate directive collisions while preserving full isolation across subclasses and maintaining backward compatibility with older Strawberry versions.

This release was contributed by [@daudln](https://github.com/daudln) in [#949](https://github.com/strawberry-graphql/strawberry-django/pull/949)

Additional contributors: [@Copilot](https://github.com/Copilot), [@bellini666](https://github.com/bellini666), [@pre-commit-ci[bot]](https://github.com/pre-commit-ci[bot])

0.88.0 - 2026-08-29
-------------------

Allow mutations with Django error handling to return interfaces by expanding them to their concrete implementations.

This release was contributed by [@Guflly](https://github.com/Guflly) in [#939](https://github.com/strawberry-graphql/strawberry-django/pull/939)

Additional contributors: [@bellini666](https://github.com/bellini666)

0.87.1 - 2026-08-26
-------------------

Fix the query optimizer dropping a manually applied `select_related` from the
`only()` mask when another field on the same model shares its name as a
prefix without a `__` boundary (e.g. `company` vs `company_branch`). This
previously made Django raise `FieldError: cannot be both deferred and
traversed using select_related at the same time` whenever only the longer
sibling was selected in the query.

This release was contributed by [@cjcontreras](https://github.com/cjcontreras) in [#945](https://github.com/strawberry-graphql/strawberry-django/pull/945)

0.87.0 - 2026-08-06
-------------------

Resolve prefetch-optimized nested connections on the event loop instead of
paying a `sync_to_async` thread hop per parent node: the nested-connection
default resolver, the queryset hook for prefetch-optimized querysets and
`totalCount` served from the prefetched window annotation no longer touch
the database, so they no longer need a worker thread.

This release was contributed by [@rcybulski1122012](https://github.com/rcybulski1122012) in [#932](https://github.com/strawberry-graphql/strawberry-django/pull/932)

Additional contributors: [@Copilot](https://github.com/Copilot)

0.86.8 - 2026-08-01
-------------------

The built-in toolbar script is now compatible with django-debug-toolbar 7.0.0,
which renders the toolbar inside a shadow DOM by default.

Previously, all DOM queries targeted `#djDebug` directly on the document,
which broke under shadow DOM isolation — `querySelector` cannot pierce a shadow
boundary.

Using a `getDebugElement()` helper that locates `#djDebug` via
the shadow root of its parent element (`#djDebugRoot`):

```js
function getDebugElement() {
  const root = document.getElementById("djDebugRoot");
  if (root) {
    return (root.shadowRoot || root).querySelector("#djDebug");
  }
  return document.getElementById("djDebug");
}
```

This also handles the `USE_SHADOW_DOM = False` fallback gracefully, keeping
backward compatibility with older versions of the toolbar.

This release was contributed by [@daudln](https://github.com/daudln) in [#926](https://github.com/strawberry-graphql/strawberry-django/pull/926)

Additional contributors: [@bellini666](https://github.com/bellini666), [@pre-commit-ci[bot]](https://github.com/pre-commit-ci[bot]), [@Copilot](https://github.com/Copilot)

0.86.7 - 2026-08-01
-------------------

Honor the `DEFAULT_PK_FIELD_NAME` setting (and per-field `key_attr`) when
resolving existing instances in mutation inputs. Previously `_parse_pk` read the
input value under `key_attr` but always looked the instance up by `pk=`, so
relation inputs and bare-id updates that reference an object by a configured
non-pk field raised `DoesNotExist` or matched the wrong row. Filters already
honored the setting; mutations now do too. The default `pk`-based path is
unchanged.

This release was contributed by [@ayushin](https://github.com/ayushin) in [#928](https://github.com/strawberry-graphql/strawberry-django/pull/928)

0.86.6 - 2026-08-01
-------------------

Fix an N+1 on `totalCount` of nested connections optimized by prefetching:
parents whose prefetched first-page partition came back empty issued one
`COUNT(*)` query each, even though an empty first page already proves the
total count is 0.

This release was contributed by [@rcybulski1122012](https://github.com/rcybulski1122012) in [#931](https://github.com/strawberry-graphql/strawberry-django/pull/931)

Additional contributors: [@Copilot](https://github.com/Copilot)

0.86.5 - 2026-07-16
-------------------

Document the Django validation cache extension and its Django cache backend options.

This release was contributed by [@w3lld1](https://github.com/w3lld1) in [#934](https://github.com/strawberry-graphql/strawberry-django/pull/934)

0.86.4 - 2026-06-20
-------------------

`@strawberry_django.type` types no longer overwrite `is_type_of` methods in superclasses.
Instead, the superclass' result will be taken into account as well.

This release was contributed by [@diesieben07](https://github.com/diesieben07) in [#922](https://github.com/strawberry-graphql/strawberry-django/pull/922)

0.86.3 - 2026-06-17
-------------------

Connection resolvers can now be annotated with a `QuerySet[Model]` return type
instead of being forced to widen it to `Iterable[Model]`:

```python
@strawberry_django.connection(DjangoCursorConnection[FruitType])
@staticmethod
def fruits() -> QuerySet[Fruit]:
    return Fruit.objects.all()
```

Previously this raised `RelayWrongResolverAnnotationError` because Django's
`QuerySet[Model]` collapses to the bare `QuerySet` class, which the relay
annotation check did not recognize as iterable.

This release was contributed by [@bellini666](https://github.com/bellini666) in [#920](https://github.com/strawberry-graphql/strawberry-django/pull/920)

0.86.2 - 2026-06-17
-------------------

Resolving a Relay node's `id` no longer goes through `sync_to_async` on every call.
`resolve_id`/`resolve_id_attr` now read the primary key directly off the in-memory
instance, removing an unnecessary thread hop (and contextvars copy) in async contexts.
The deferred-field fallback still bridges database access safely.

This release was contributed by [@bellini666](https://github.com/bellini666) in [#921](https://github.com/strawberry-graphql/strawberry-django/pull/921)

0.86.1 - 2026-06-10
-------------------

Fix `offset_paginated` fields applying the filter pipeline twice per resolution.

`StrawberryOffsetPaginatedExtension.resolve` forwards `filters`/`order`/`pagination`
to the inner resolver (so extensions and custom resolvers can access them), but then
re-applied them on the queryset the resolver returned. Filters, permission filtering
and the optimizer pass all ran twice; for a filter spanning a multivalued relation
the second `.filter()` duplicated the relation JOINs, which can grow the intermediate
row count quadratically and turn a sub-second query into a multi-minute one.

The queryset returned by the inner resolver is now passed straight to
`resolve_paginated`, matching the behavior of relay connection fields.

This release was contributed by [@aprams](https://github.com/aprams) in [#916](https://github.com/strawberry-graphql/strawberry-django/pull/916)

0.86.0 - 2026-05-23
-------------------

`DateFilterLookup`, `TimeFilterLookup` and `DatetimeFilterLookup` no longer require a type parameter, matching `StrFilterLookup`. The generated GraphQL input names also lose their type prefix (e.g. `DateDateFilterLookup` becomes `DateFilterLookup`).

```python
@strawberry_django.filter_type(models.Project)
class ProjectFilter:
    due_date: strawberry_django.DateFilterLookup | None
```

Migrating:

- Drop the type argument from `StrFilterLookup[str]`, `DateFilterLookup[datetime.date]`, etc. The bare lookup now works; the bracket form still resolves to the same class but emits a `DeprecationWarning`.
- `DatetimeFilterLookup.date` and `.time` now accept `Date` / `Time` values (previously typed as `Int`, which never matched Django's `__date` / `__time` transforms).
- `TimeFilterLookup.date` and `.time` were removed. Django's `__date` / `__time` transforms don't apply to `TimeField`.

This release was contributed by [@bellini666](https://github.com/bellini666) in [#910](https://github.com/strawberry-graphql/strawberry-django/pull/910)

0.85.0 - 2026-05-23
-------------------

**Breaking change**: `PAGINATION_MAX_LIMIT` now defaults to `100` instead of `None`, so clients can
no longer request more than 100 rows in a single page by default.

Previously, the cap was off and `PAGINATION_DEFAULT_LIMIT` only applied when the client omitted the
limit, which let any client send `limit: 9999999` and receive the full table in one response.

To restore the old behavior, set `PAGINATION_MAX_LIMIT` to `None` in `STRAWBERRY_DJANGO`
(not recommended for production).

This release was contributed by [@bellini666](https://github.com/bellini666) in [#909](https://github.com/strawberry-graphql/strawberry-django/pull/909)

Additional contributors: [@Copilot](https://github.com/Copilot)

0.84.0 - 2026-05-03
-------------------

Propagate child-type `only=` hints through method resolvers that declare the
relation via `select_related`. Previously they were silently dropped, causing
deferred loads or `KeyError`s on descriptors without a deferred-load fallback
(e.g. `djmoney.MoneyField`) once the parent's `select_related` reached past a
single hop.

```python
@strawberry_django.type(Child)
class ChildType:
    @strawberry_django.field(only=["extra_data"])
    def extra(self) -> str:
        return self.extra_data


@strawberry_django.type(Parent)
class ParentType:
    @strawberry_django.field(select_related=["child", "child__site"])
    def child(self) -> ChildType | None:
        return self.child
```

`child.extra_data` is now included in the parent's first SELECT.

This release was contributed by [@bellini666](https://github.com/bellini666) in [#905](https://github.com/strawberry-graphql/strawberry-django/pull/905)

0.83.0 - 2026-05-03
-------------------

Drop support for Django 4.2.
- Django 4.2 will reach end of support on April 30, 2026. check [here](https://endoflife.date/django)

Drop support for Django 5.0.
- Django 5.0 has reached end of support on April 2, 2025. See https://endoflife.date/django

Drop support for Django 5.1.
- Django 5.1 has reached end of support on December 2, 2025. See https://endoflife.date/django

This release was contributed by [@p-r-a-v-i-n](https://github.com/p-r-a-v-i-n) in [#897](https://github.com/strawberry-graphql/strawberry-django/pull/897)

0.82.1 - 2026-03-28
-------------------

Fix `FieldError` when using the optimizer with `django-polymorphic` models.

The optimizer now uses the CamelCase model name for polymorphic optimization hints (e.g., `ArtProject___field` instead of `app_label__artproject___field`). This ensures that `django-polymorphic` correctly handles mismatched optimization hints during the realization of mixed querysets by raising an `AssertionError` (which it catches) instead of an unhandled `FieldError`. This change also avoids potential name collisions with lowercase reverse relations in multi-table inheritance.

A `polymorphic` optional dependency extra has been added, which sets the lower limit version to `4.0.0`. Install with `pip install strawberry-graphql-django[polymorphic]` to pull in `django-polymorphic`.

This release was contributed by [@valkrypton](https://github.com/valkrypton) in [#894](https://github.com/strawberry-graphql/strawberry-django/pull/894)

Additional contributors: [@bellini666](https://github.com/bellini666)

0.82.0 - 2026-03-15
-------------------

Fix `FieldExtension` arguments being silently lost on `StrawberryDjangoField`.

When a `FieldExtension` appended arguments to `field.arguments` in its `apply()` method, the arguments worked with `strawberry.field` but silently disappeared with `strawberry_django.field`. This was because the mixin chain (Pagination → Ordering → Filters → Base) created a new list on every `.arguments` access, so `.append()` mutated a temporary copy.

Added a caching `arguments` property to `StrawberryDjangoField` so that the first access computes and caches the full arguments list, and subsequent accesses (including `.append()` from extensions) operate on the same cached list.

This release was contributed by [@bellini666](https://github.com/bellini666) in [#892](https://github.com/strawberry-graphql/strawberry-django/pull/892)

0.81.0 - 2026-03-15
-------------------

Fix `StrFilterLookup` so it can be used without a type parameter (e.g., `name: StrFilterLookup | None`). Previously this raised `TypeError: "StrFilterLookup" is generic, but no type has been passed` at schema build time.

This release was contributed by [@bellini666](https://github.com/bellini666) in [#891](https://github.com/strawberry-graphql/strawberry-django/pull/891)

0.80.0 - 2026-03-08
-------------------

Add support for graphql-core 3.3.x alongside existing 3.2.x support.

The minimum supported version of strawberry-graphql has been increased to 0.310.1.
When using the graphql-core 3.3.x series, the minimum supported version is 3.3.0a12.

This release was contributed by [@bellini666](https://github.com/bellini666) in [#850](https://github.com/strawberry-graphql/strawberry-django/pull/850)

0.79.2 - 2026-03-08
-------------------

Fix docs example for `process_filters` custom filter method where `prefix` was missing a trailing `__`, causing Django `FieldError`. Also add a `UserWarning` in `process_filters()` when a non-empty prefix doesn't end with `__` to help users catch this mistake early.

This release was contributed by [@Ckk3](https://github.com/Ckk3) in [#883](https://github.com/strawberry-graphql/strawberry-django/pull/883)

0.79.1 - 2026-03-04
-------------------

Fix FK `_id` fields (e.g. `color_id: auto`) in input types failing with `mutations.create()`. Previously, `prepare_create_update()` didn't recognize FK attnames, causing the value to be silently dropped and `full_clean()` to fail. Now attname fields are mapped and their raw PK values are passed through directly.

This release was contributed by [@bellini666](https://github.com/bellini666) in [#880](https://github.com/strawberry-graphql/strawberry-django/pull/880)

0.79.0 - 2026-03-01
-------------------

Pass `Info` instead of `GraphQLResolveInfo` to callables provided in `prefetch_related` and `annotate` arguments of `strawberry_django.field`.

This is technically a breaking change because the argument type passed to these callables has changed. However, `Info` acts as a proxy for `GraphQLResolveInfo` and is compatible with the utilities typically used within prefetch or annotate functions, such as `optimize`.

This release was contributed by [@rcybulski1122012](https://github.com/rcybulski1122012) in [#872](https://github.com/strawberry-graphql/strawberry-django/pull/872)

0.78.0 - 2026-02-28
-------------------

Add `skip_queryset_filter` parameter to `filter_field()` for declaring virtual (non-filtering) fields on filter types.

Fields marked with `skip_queryset_filter=True` appear in the GraphQL input type but are not applied as database filters. They are accessible via `self.<field>` in custom filter methods, making them useful for passing parameters like thresholds or configuration values.

```python
@strawberry_django.filter_type(models.Fruit)
class FruitFilter:
    min_similarity: float | None = strawberry_django.filter_field(
        default=0.3, skip_queryset_filter=True
    )

    @strawberry_django.filter_field
    def search(
        self, info: Info, queryset: QuerySet[models.Fruit], value: str, prefix: str
    ):
        if self.min_similarity is not None:
            queryset = queryset.annotate(
                similarity=TrigramSimilarity(f"{prefix}name", value)
            ).filter(similarity__gte=self.min_similarity)
        return queryset, Q()
```

This release was contributed by [@bellini666](https://github.com/bellini666) in [#876](https://github.com/strawberry-graphql/strawberry-django/pull/876)

0.77.0 - 2026-02-28
-------------------

Automatically inject FK fields into `.only()` on user-provided `Prefetch` querysets
when the `only` optimization is enabled.

This prevents N+1 queries caused by Django re-fetching the FK field needed to match
prefetched rows back to parent objects.

The optimizer now correctly resolves reverse relations by `related_name` and restricts
FK injection to `ManyToOneRel`, `OneToOneRel`, and `GenericRelation`.

This release was contributed by [@bellini666](https://github.com/bellini666) in [#874](https://github.com/strawberry-graphql/strawberry-django/pull/874)

0.76.2 - 2026-02-28
-------------------

Fix N+1 queries when using `optimize()` inside a `Prefetch` object with `.only()` optimization. The optimizer now correctly auto-adds the FK field needed by Django to match prefetched objects back to their parent.

This release was contributed by [@bellini666](https://github.com/bellini666) in [#873](https://github.com/strawberry-graphql/strawberry-django/pull/873)

0.76.1 - 2026-02-28
-------------------

Fix optimizer skipping optimization entirely for aliased fields. When a GraphQL query uses aliases for the same field (e.g., `a: milestones { id }` and `b: milestones { id }`), the optimizer now merges them into a single prefetch instead of skipping optimization, preventing N+1 queries.

Aliases with different arguments (e.g., `a: issues(filters: {search: "Foo"})` and `b: issues(filters: {search: "Bar"})`) are still skipped, since a single prefetch cannot satisfy both filter sets and optimizing one would produce wrong results for the other.

This release was contributed by [@bellini666](https://github.com/bellini666) in [#871](https://github.com/strawberry-graphql/strawberry-django/pull/871)

0.76.0 - 2026-02-28
-------------------

Add native federation support via `strawberry_django.federation` module.

New decorators that combine `strawberry_django` functionality with Apollo Federation:

- `strawberry_django.federation.type` - Federation-aware Django type with auto-generated `resolve_reference`
- `strawberry_django.federation.interface` - Federation-aware Django interface
- `strawberry_django.federation.field` - Federation-aware Django field with directives like `@external`, `@requires`, `@provides`

Example usage:

```python
import strawberry
import strawberry_django
from strawberry.federation import Schema


@strawberry_django.federation.type(models.Product, keys=["upc"])
class Product:
    upc: strawberry.auto
    name: strawberry.auto
    price: strawberry.auto
    # resolve_reference is automatically generated!


schema = Schema(query=Query)
```

The auto-generated `resolve_reference` methods support composite keys and multiple keys, and integrate with the query optimizer.

**Note:** This release requires `strawberry-graphql>=0.303.0`.

0.75.3 - 2026-02-26
-------------------

Add support for strawberry-graphql 0.307.x.

Also, the deprecated `asserts_errors` parameter has been removed from test client `query()` methods. Use `assert_no_errors` instead.

This release was contributed by [@bellini666](https://github.com/bellini666) in [#870](https://github.com/strawberry-graphql/strawberry-django/pull/870)

Additional contributors: [@Copilot](https://github.com/Copilot)

0.75.2 - 2026-02-18
-------------------

Fixes compatibility with `strawberry-graphql>=0.296.0` by ensuring proper `Info` type resolution.

`Info` is now imported at runtime and resolver arguments include explicit type annotations.
This aligns with the updated behavior where parameter injection is strictly **type-hint based** rather than name-based.

Before, resolvers relying on implicit name-based injection could fail under newer Strawberry versions.

After this change, resolvers work correctly with the stricter type-based injection system introduced in newer releases.

This release was contributed by [@daudln](https://github.com/daudln) in [#866](https://github.com/strawberry-graphql/strawberry-django/pull/866)

Additional contributors: [@pre-commit-ci[bot]](https://github.com/pre-commit-ci[bot])

0.75.1 - 2026-02-15
-------------------

Fix `DuplicatedTypeName` errors when using `FilterLookup[str]` by:

- Exporting `StrFilterLookup` from the top-level `strawberry_django` module
- Adding a deprecation warning when using `FilterLookup[str]` or `FilterLookup[uuid.UUID]`
- Updating documentation to recommend using specific lookup types

Users should migrate from:
```python
from strawberry_django import FilterLookup


@strawberry_django.filter_type(models.Fruit)
class FruitFilter:
    name: FilterLookup[str] | None
```

To:
```python
from strawberry_django import StrFilterLookup


@strawberry_django.filter_type(models.Fruit)
class FruitFilter:
    name: StrFilterLookup | None
```

This release was contributed by [@bellini666](https://github.com/bellini666) in [#851](https://github.com/strawberry-graphql/strawberry-django/pull/851)

0.75.0 - 2026-01-27
-------------------

Adds support for Django-style relationship traversal in `strawberry_django.field(field_name=...)` using `LOOKUP_SEP` (`__`). You can now flatten related objects or scalar fields without custom resolvers.

Examples:

```python
@strawberry_django.type(User)
class UserType:
    role: RoleType | None = strawberry_django.field(
        field_name="assigned_role__role",
    )

    role_name: str | None = strawberry_django.field(
        field_name="assigned_role__role__name",
    )
```

The traversal returns `None` if an intermediate relationship is `None`. Documentation and tests cover the new behavior, including optimizer query counts.

This release was contributed by [@bellini666](https://github.com/bellini666) in [#852](https://github.com/strawberry-graphql/strawberry-django/pull/852)

0.74.2 - 2026-01-27
-------------------

Fix offset pagination extensions so they receive pagination, order, and filter
arguments consistently with connection fields. This allows extensions to inspect
filters for permission/validation while keeping resolvers tolerant of missing
params.

0.74.1 - 2026-01-18
-------------------

Pagination `pageInfo.limit` now returns the actual limit applied (after defaults and max caps), not the raw request value.

For example, with `PAGINATION_DEFAULT_LIMIT=20`, `PAGINATION_MAX_LIMIT=50`:

```graphql
{ fruits(pagination: { limit: null }) { pageInfo { limit } } }
```

Before:
```json
{
  "data": {
    "fruits": {
      "pageInfo": {
        "limit": null
      }
    }
  }
}
```

After:
```json
{
  "data": {
    "fruits": {
      "pageInfo": {
        "limit": 20
      }
    }
  }
}
```

Also fixes `limit: null` to use `PAGINATION_DEFAULT_LIMIT` instead of `PAGINATION_MAX_LIMIT`.

This release was contributed by [@bellini666](https://github.com/bellini666) in [#848](https://github.com/strawberry-graphql/strawberry-django/pull/848)

0.74.0 - 2026-01-17
-------------------

Add configurable `PAGINATION_MAX_LIMIT` setting to cap pagination requests, preventing clients from requesting unlimited data via `limit: null` or excessive limits.

This addresses security and performance concerns by allowing projects to enforce a maximum number of records that can be requested through pagination.

**Configuration:**

```python
STRAWBERRY_DJANGO = {
    "PAGINATION_MAX_LIMIT": 1000,  # Cap all requests to 1000 records
}
```

When set, any client request with `limit: null`, negative limits, or limits exceeding the configured maximum will be capped to `PAGINATION_MAX_LIMIT`. Defaults to `None` (unlimited) for backward compatibility, though setting a limit is recommended for production environments.

Works with both offset-based and window-based pagination.

This release was contributed by [@bellini666](https://github.com/bellini666) in [#847](https://github.com/strawberry-graphql/strawberry-django/pull/847)

0.73.1 - 2026-01-09
-------------------

This release fixes a bug, which caused nested prefetch_related hints to get incorrectly merged
in certain cases.

This release was contributed by [@diesieben07](https://github.com/diesieben07) in [#839](https://github.com/strawberry-graphql/strawberry-django/pull/839)

0.73.0 - 2026-01-04
-------------------

Nothing changed, testing the new release process using `autopub`.

0.72.2 - 2026-01-04
-------------------

Nothing changed, testing the new release process using `autopub`.

This release was contributed by [@bellini666](https://github.com/bellini666) in [#837](https://github.com/strawberry-graphql/strawberry-django/pull/837)

0.72.0 - 2025-12-28
-------------------

## What's Changed
* feat: use the new type-friendly way to define scalars from Strawberry by [@bellini666](https://github.com/bellini666) in [#832](https://github.com/strawberry-graphql/strawberry-django/pull/832)

0.71.0 - 2025-12-26
-------------------

## What's Changed
* feat: Add string-based lookups for UUID fields by [@Akay7](https://github.com/Akay7) in [#829](https://github.com/strawberry-graphql/strawberry-django/pull/829)
* feat: make messages if there's assert_no_errors more verbose by [@Akay7](https://github.com/Akay7) in [#828](https://github.com/strawberry-graphql/strawberry-django/pull/828)
* refactor: replace deprecated _enum_definition with __strawberry_definition__ (https://github.com/strawberry-graphql/strawberry-django/commit/9acb4b25aa5cae25243ac48c4f1c7287db1216cc)
* fix(filters): use StrawberryField for DjangoModelFilterInput to respect python_name (https://github.com/strawberry-graphql/strawberry-django/commit/a3d9f14b8be14ebe1d2eebaa2daeb4680016e6e7)

0.70.1 - 2025-12-08
-------------------

## What's Changed
* fix(input): use None as default for Maybe fields instead of UNSET by [@bellini666](https://github.com/bellini666) in [#824](https://github.com/strawberry-graphql/strawberry-django/pull/824)

0.70.0 - 2025-12-06
-------------------

## What's Changed
* feat: add support for strawberry.Maybe type in mutations and filter processing by [@deepak-singh](https://github.com/deepak-singh) in [#805](https://github.com/strawberry-graphql/strawberry-django/pull/805)

0.69.0 - 2025-12-06
-------------------

## What's changed

* feat: use prefetch_related for FK with nested annotations (https://github.com/strawberry-graphql/strawberry-django/commit/a6b3f85f80064093137602d3bd79c8a525fbe9ca)

0.68.0 - 2025-12-03
-------------------

## What's Changed
* feat: declare support for django 6.0 by [@bellini666](https://github.com/bellini666) in [#821](https://github.com/strawberry-graphql/strawberry-django/pull/821)
* docs: add comprehensive guides for production usage by [@bellini666](https://github.com/bellini666) in [#810](https://github.com/strawberry-graphql/strawberry-django/pull/810)
* chore(examples): modernize examples with modular apps and current best practices by [@bellini666](https://github.com/bellini666) in [#811](https://github.com/strawberry-graphql/strawberry-django/pull/811)
* docs: fix critical code example errors and typos by [@bellini666](https://github.com/bellini666) in [#819](https://github.com/strawberry-graphql/strawberry-django/pull/819)

0.67.2 - 2025-11-23
-------------------

## What's changed

* fix: fix wrong total_count when using distinct on m2m/o2m relationships (ff1f016fbd95ddaa7cd76cd712a58ad460ca87df)

0.67.1 - 2025-11-22
-------------------

## What's Changed
* fix: fix n+1 regression with fragments and custom connections by [@bellini666](https://github.com/bellini666) in [#809](https://github.com/strawberry-graphql/strawberry-django/pull/809)
* fix: docs by [@wimble3](https://github.com/wimble3) in [#802](https://github.com/strawberry-graphql/strawberry-django/pull/802)

0.67.0 - 2025-10-18
-------------------

## What's Changed

Note: If you have a custom connection that defines a `resolve_connection` method, ensure that you have `**kwargs` in case you are not defining all possible keyword parameters.

* feat: Forward custom kwargs to relay connection resolver by [@stygmate](https://github.com/stygmate) in [#801](https://github.com/strawberry-graphql/strawberry-django/pull/801)

0.66.2 - 2025-10-15
-------------------

## What's changed

* fix: fix one extra broken future annotations with the new | syntax (https://github.com/strawberry-graphql/strawberry-django/commit/cb9df84f64755074e37ddbad5f11ef1e0eadfd23)

0.66.1 - 2025-10-14
-------------------

## What's Changed
* fix: fix broken future annotations with the new | syntax by [@bellini666](https://github.com/bellini666) in [#800](https://github.com/strawberry-graphql/strawberry-django/pull/800)

0.66.0 - 2025-10-12
-------------------

## What's Changed
* feat: support for Python 3.14 and drop 3.9, which has reached EOL by [@bellini666](https://github.com/bellini666) in [#795](https://github.com/strawberry-graphql/strawberry-django/pull/795)
* fix: fix debug toolbar integration to work with v6.0 by [@bellini666](https://github.com/bellini666) in [#796](https://github.com/strawberry-graphql/strawberry-django/pull/796)
* fix: Fix typo in depecation message for order decorator by [@zvyn](https://github.com/zvyn) in [#785](https://github.com/strawberry-graphql/strawberry-django/pull/785)

0.65.1 - 2025-07-26
-------------------

## What's changed

* fix(field): prevent early ImportError on Field.type to break (https://github.com/strawberry-graphql/strawberry-django/commit/a353b4f376fce9fb3b4faf88a1f92bcad857ea49)

0.65.0 - 2025-07-20
-------------------

## What's Changed
* Relay pagination optimizations by [@Kitefiko](https://github.com/Kitefiko) in [#777](https://github.com/strawberry-graphql/strawberry-django/pull/777)

0.64.0 - 2025-07-19
-------------------

## What's changed

* feat: bump minimum Strawberry version to 0.276.2

0.63.0 - 2025-07-16
-------------------

## What's Changed
* fix: ensure dataclass's kwarg-only is specified to allow mixing fields (closes [#768](https://github.com/strawberry-graphql/strawberry-django/pull/768)) by [@axieum](https://github.com/axieum) in [#769](https://github.com/strawberry-graphql/strawberry-django/pull/769)
* fix: handle lazy filters and ordering in strawberry_django.connection by [@rcybulski1122012](https://github.com/rcybulski1122012) in [#773](https://github.com/strawberry-graphql/strawberry-django/pull/773)
* docs: Fix minor typo "recommented". by [@roelzkie15](https://github.com/roelzkie15) in [#775](https://github.com/strawberry-graphql/strawberry-django/pull/775)
* test: pytest-xdist for parallel testing by [@roelzkie15](https://github.com/roelzkie15) in [#776](https://github.com/strawberry-graphql/strawberry-django/pull/776)

0.62.0 - 2025-06-16
-------------------

## What's Changed
* delete unused filters for creating mutations by [@star2000](https://github.com/star2000) in [#761](https://github.com/strawberry-graphql/strawberry-django/pull/761)
* fix: fix filters using lazy annotations by [@bellini666](https://github.com/bellini666) in [#765](https://github.com/strawberry-graphql/strawberry-django/pull/765)
* Add support for AND/OR filters to be lists by [@soby](https://github.com/soby) in [#762](https://github.com/strawberry-graphql/strawberry-django/pull/762)

0.61.0 - 2025-06-08
-------------------

## What's Changed
* feat(security): disallow mutations without filters by [@star2000](https://github.com/star2000) in [#755](https://github.com/strawberry-graphql/strawberry-django/pull/755)
* fix(ordering): fix lazy types in ordering by [@bellini666](https://github.com/bellini666) in [#759](https://github.com/strawberry-graphql/strawberry-django/pull/759)

0.60.0 - 2025-05-24
-------------------

## What's Changed
* fix(optimizer): Pass accurate "info" parameter to PrefetchCallable and AnnotateCallable by [@diesieben07](https://github.com/diesieben07) in [#742](https://github.com/strawberry-graphql/strawberry-django/pull/742)
* feat: wrap resolvers in `django_resolver(...)` to ensure appropriate async/sync context by [@axieum](https://github.com/axieum) in [#746](https://github.com/strawberry-graphql/strawberry-django/pull/746)

0.59.1 - 2025-05-06
-------------------

## What's Changed
* fix: Fix "ordering" for connections and offset_paginated by [@diesieben07](https://github.com/diesieben07) in [#741](https://github.com/strawberry-graphql/strawberry-django/pull/741)

0.59.0 - 2025-04-30
-------------------

## Highlights

This release brings some very interesting features, thanks to [@diesieben07](https://github.com/diesieben07) 🍓
- A new ordering type is now available, created using `⁠@strawberry_django.order_type`. This type uses a list for specifying ordering criteria instead of an object, making it easier and more flexible to apply multiple orderings, ensuring they will keep their order. Check the [ordering docs](https://strawberry.rocks/docs/django/guide/ordering) for more info on how to use it
- Support for "true" cursor-based pagination in connections, using the new `DjangoCursorConnection` type. Check the [relay docs](https://strawberry.rocks/docs/django/guide/relay#cursor-based-connections) for more info on how to use it

Also, to maintain consistency across the codebase, we have renamed several classes and functions. The old names are still available for import and use, making this a non-breaking change, but they are marked as deprecated and will eventually be removed in the future. The renames are as follows:

- `ListConnectionWithTotalCount` got renamed to `DjangoListConnection`
- `strawberry_django.filter` got renamed to `strawberry_django.filter_type`

## What's Changed
* feat: Add new ordering method allowing ordering by multiple fields by [@diesieben07](https://github.com/diesieben07) in [#679](https://github.com/strawberry-graphql/strawberry-django/pull/679)
* feat: Add support for "true" cursor based pagination in connections by [@diesieben07](https://github.com/diesieben07) in [#730](https://github.com/strawberry-graphql/strawberry-django/pull/730)
* refactor: rename ListConnectionWithTotalCount and filter for consistency by [@bellini666](https://github.com/bellini666) in [#739](https://github.com/strawberry-graphql/strawberry-django/pull/739)
* fix: Fix duplicate LOOKUP_SEP being used when field hints are used with polymorphic queries by [@diesieben07](https://github.com/diesieben07) in [#736](https://github.com/strawberry-graphql/strawberry-django/pull/736)
* fix: Fix a minor typing issue by [@diesieben07](https://github.com/diesieben07) in [#738](https://github.com/strawberry-graphql/strawberry-django/pull/738)
* docs: Fix resolvers.md by [@Hermotimos](https://github.com/Hermotimos) in [#735](https://github.com/strawberry-graphql/strawberry-django/pull/735)

0.58.0 - 2025-04-04
-------------------

## What's Changed
* feat: Official Django 5.2 support by [@bellini666](https://github.com/bellini666) in [#728](https://github.com/strawberry-graphql/strawberry-django/pull/728)
* feat: Improve handling of polymorphism in the optimizer by [@diesieben07](https://github.com/diesieben07) in [#720](https://github.com/strawberry-graphql/strawberry-django/pull/720)
* fix: Compatibility with Django Debug Toolbar 5.1+ by [@cpontvieux-systra](https://github.com/cpontvieux-systra) in [#725](https://github.com/strawberry-graphql/strawberry-django/pull/725)
* fix: Ensure max_results is consistently applied for connections by [@Mapiarz](https://github.com/Mapiarz) in [#727](https://github.com/strawberry-graphql/strawberry-django/pull/727)
* chore: Update mutations.py to expose the full_clean parameter by [@keithhackbarth](https://github.com/keithhackbarth) in [#701](https://github.com/strawberry-graphql/strawberry-django/pull/701)

0.57.1 - 2025-03-22
-------------------

## What's Changed
* Improve fallback primary key ordering unit tests by [@SupImDos](https://github.com/SupImDos) in [#716](https://github.com/strawberry-graphql/strawberry-django/pull/716)
* Fix unnecessary window pagination being used by [@diesieben07](https://github.com/diesieben07) in [#719](https://github.com/strawberry-graphql/strawberry-django/pull/719)

0.57.0 - 2025-03-02
-------------------

## What's Changed
* Order unordered querysets by primary key by [@SupImDos](https://github.com/SupImDos) in [#715](https://github.com/strawberry-graphql/strawberry-django/pull/715)

0.56.0 - 2025-02-16
-------------------

## What's Changed
* Add support for the the general `Geometry` type by [@shmoon-kr](https://github.com/shmoon-kr) in [#709](https://github.com/strawberry-graphql/strawberry-django/pull/709)

0.55.2 - 2025-02-12
-------------------

## What's Changed
* Move `django-tree-queries` dependency to dev (it was wrongly added to main dependencies) (https://github.com/strawberry-graphql/strawberry-django/commit/fec457e589646dc4790f80c67286da714871a81c)

0.55.1 - 2025-01-26
-------------------

## What's Changed
* docs: fix inverted link tags by [@pbratkowski](https://github.com/pbratkowski) in [#692](https://github.com/strawberry-graphql/strawberry-django/pull/692)
* docs: fix typo by [@ticosax](https://github.com/ticosax) in [#696](https://github.com/strawberry-graphql/strawberry-django/pull/696)
* fix: omit TestClient from pytest's test discovery by [@pbratkowski](https://github.com/pbratkowski) in [#694](https://github.com/strawberry-graphql/strawberry-django/pull/694)
* fix(optimizer): Avoid merging prefetches when using aliases by [@bellini666](https://github.com/bellini666) in [#698](https://github.com/strawberry-graphql/strawberry-django/pull/698)

0.55.0 - 2025-01-12
-------------------

## What's Changed
* feat: Allow setting max_results for connection fields by [@bellini666](https://github.com/bellini666) in [#689](https://github.com/strawberry-graphql/strawberry-django/pull/689)

0.54.0 - 2025-01-09
-------------------

## What's Changed
* feat: Bump strawberry minumum version to 0.257.0, which contains a fix for https://github.com/strawberry-graphql/strawberry/security/advisories/GHSA-5xh2-23cc-5jc6 by [@bellini666](https://github.com/bellini666) in [#688](https://github.com/strawberry-graphql/strawberry-django/pull/688)

0.53.3 - 2025-01-07
-------------------

## What's changed

* fix(mutations): Make sure we skip refetch when the optimizer is disabled (https://github.com/strawberry-graphql/strawberry-django/commit/06f62c74a37fc20d3122e7528add8e6c6119e591)

0.53.2 - 2025-01-07
-------------------

## What's Changed
* fix: skip empty choice value when generating enums from choices by [@fabien-michel](https://github.com/fabien-michel) in [#687](https://github.com/strawberry-graphql/strawberry-django/pull/687)
* test: Replace django mptt with django tree queries for tests by [@kwongtn](https://github.com/kwongtn) in [#684](https://github.com/strawberry-graphql/strawberry-django/pull/684)

0.53.1 - 2025-01-03
-------------------

## What's Changed
* fix(optimizer): Fix nested pagination optimization for m2m relations by [@bellini666](https://github.com/bellini666) in [#681](https://github.com/strawberry-graphql/strawberry-django/pull/681)
* Update test scope to include django 5.1 by [@kwongtn](https://github.com/kwongtn) in [#683](https://github.com/strawberry-graphql/strawberry-django/pull/683)

0.53.0 - 2024-12-21
-------------------

## What's Changed
* Support multi-level nested create/update with model `full_clean()` by [@philipstarkey](https://github.com/philipstarkey) in [#659](https://github.com/strawberry-graphql/strawberry-django/pull/659)

0.52.1 - 2024-12-18
-------------------

## What's Changed
* fix(optimizer): Prevent issuing duplicated queries for certain uses of first() and get() by [@diesieben07](https://github.com/diesieben07) in [#675](https://github.com/strawberry-graphql/strawberry-django/pull/675)

0.52.0 - 2024-12-15
-------------------

## What's Changed
* fix(pagination)!: Use `PAGINATION_DEFAULT_LIMIT` when limit is not provided by [@bellini666](https://github.com/bellini666) in [#673](https://github.com/strawberry-graphql/strawberry-django/pull/673)
* fix(mutations): Refetch instances to optimize the return value by [@bellini666](https://github.com/bellini666) in [#674](https://github.com/strawberry-graphql/strawberry-django/pull/674)

0.51.0 - 2024-12-08
-------------------

## What's Changed
* Fix Django permissions diagram syntax by [@sersorrel](https://github.com/sersorrel) in [#663](https://github.com/strawberry-graphql/strawberry-django/pull/663)
* allow FullCleanOptions in full_clean arg annotation by [@g-as](https://github.com/g-as) in [#667](https://github.com/strawberry-graphql/strawberry-django/pull/667)
* Forward metadata when processing django type by [@g-as](https://github.com/g-as) in [#666](https://github.com/strawberry-graphql/strawberry-django/pull/666)
* Added missing unpacking of strawberry.LazyType to optimzer.py by [@NT-Timm](https://github.com/NT-Timm) in [#670](https://github.com/strawberry-graphql/strawberry-django/pull/670)
* Improved language in mutations docs by [@KyeRussell](https://github.com/KyeRussell) in [#668](https://github.com/strawberry-graphql/strawberry-django/pull/668)
* Batch Mutations for creating, updating, and deleting [#438](https://github.com/strawberry-graphql/strawberry-django/pull/438) by [@keithhackbarth](https://github.com/keithhackbarth) in [#653](https://github.com/strawberry-graphql/strawberry-django/pull/653)
* docs: fix import typo by [@lozhkinandrei](https://github.com/lozhkinandrei) in [#661](https://github.com/strawberry-graphql/strawberry-django/pull/661)
* docs: Fix incorrect import paths in faq.md by [@videvide](https://github.com/videvide) in [#669](https://github.com/strawberry-graphql/strawberry-django/pull/669)

0.50.0 - 2024-11-09
-------------------

## What's Changed
* feat: New Paginated generic to be used as a wrapped for paginated results by [@bellini666](https://github.com/bellini666) in [#642](https://github.com/strawberry-graphql/strawberry-django/pull/642) (learn how to use it [in the docs page](https://strawberry.rocks/docs/django/guide/pagination#offsetpaginated-generic))
* Update filtering caution in mutations.md by [@ldynia](https://github.com/ldynia) in [#648](https://github.com/strawberry-graphql/strawberry-django/pull/648)
* update model_property path in the doc by [@alainburindi](https://github.com/alainburindi) in [#654](https://github.com/strawberry-graphql/strawberry-django/pull/654)

0.49.1 - 2024-10-19
-------------------

## What's Changed
* docs: Remove mention about having to enable subscriptions in the docs by [@bellini666](https://github.com/bellini666) in [#645](https://github.com/strawberry-graphql/strawberry-django/pull/645)
* Add unit tests for partial input optional field behaviour in update mutations by [@SupImDos](https://github.com/SupImDos) in [#638](https://github.com/strawberry-graphql/strawberry-django/pull/638)
* fix: Make sure that async fields always return Awaitables by [@bellini666](https://github.com/bellini666) in [#646](https://github.com/strawberry-graphql/strawberry-django/pull/646)

0.49.0 - 2024-10-17
-------------------

## What's Changed
* feat: Official support for Python 3.13 and drop support for Python 3.8 which has reached EOL by [@bellini666](https://github.com/bellini666) in [#643](https://github.com/strawberry-graphql/strawberry-django/pull/643)
* Changed the recommended library for JWT Authentication in Django to strawberry-django-auth by [@pkrakesh](https://github.com/pkrakesh) in [#633](https://github.com/strawberry-graphql/strawberry-django/pull/633)

0.48.0 - 2024-09-24
-------------------

## What's Changed
* Change default Relay input m2m types from `ListInput[NodeInputPartial]` to `ListInput[NodeInput]` by [@SupImDos](https://github.com/SupImDos) in [#630](https://github.com/strawberry-graphql/strawberry-django/pull/630)
* refactor: Remove guardian ObjectPermissionChecker monkey patch by [@bellini666](https://github.com/bellini666) in [#631](https://github.com/strawberry-graphql/strawberry-django/pull/631)

0.47.2 - 2024-09-04
-------------------

## What's Changed
* Fix calculation of `has_next_page` in `resolve_connection_from_cache` by [@SupImDos](https://github.com/SupImDos) in [#622](https://github.com/strawberry-graphql/strawberry-django/pull/622)
* Update docs for main website by [@patrick91](https://github.com/patrick91) in [#605](https://github.com/strawberry-graphql/strawberry-django/pull/605)
* docs: Update docs URLs to point to the new location by [@bellini666](https://github.com/bellini666) in [#606](https://github.com/strawberry-graphql/strawberry-django/pull/606)
* docs: General doc improvements by [@bellini666](https://github.com/bellini666) in [#610](https://github.com/strawberry-graphql/strawberry-django/pull/610)

0.47.1 - 2024-07-24
-------------------

## What's Changed
* fix: Fix debug toolbar upgrade issue by [@bellini666](https://github.com/bellini666) in [#600](https://github.com/strawberry-graphql/strawberry-django/pull/600)
* fix: Only set False to clear FileFields when updating an instance by [@bellini666](https://github.com/bellini666) in [#601](https://github.com/strawberry-graphql/strawberry-django/pull/601)

0.47.0 - 2024-07-18
-------------------

## What's Changed
* feat: Bump strawberry to [0.236.0](https://github.com/strawberry-graphql/strawberry/releases/tag/0.236.0) and refactor changed imports by [@bellini666](https://github.com/bellini666) in [#591](https://github.com/strawberry-graphql/strawberry-django/pull/591)

0.46.2 - 2024-07-14
-------------------

## What's Changed
* refactor(optimizer): Split optimizer code to make it cleaner and easier to understand/maintain by [@bellini666](https://github.com/bellini666) in [#575](https://github.com/strawberry-graphql/strawberry-django/pull/575)
* fix(optimizer): Convert select_related into Prefetch when the type defines a custom get_queryset by [@bellini666](https://github.com/bellini666) in [#583](https://github.com/strawberry-graphql/strawberry-django/pull/583)
* fix(optimizer): Avoid extra queries for prefetches with existing prefetch hints by [@bellini666](https://github.com/bellini666) in [#582](https://github.com/strawberry-graphql/strawberry-django/pull/582)
* fix: Do not try to call an ordering object's `order` method if it is not a decorated method by [@bellini666](https://github.com/bellini666) in [#584](https://github.com/strawberry-graphql/strawberry-django/pull/584)
* fix: Avoid pagination failures when filtering connection by last without before/after by [@bellini666](https://github.com/bellini666) in [#585](https://github.com/strawberry-graphql/strawberry-django/pull/585)

0.46.1 - 2024-06-30
-------------------

## What's Changed
* fix: Fix and test optimizer with polymorphic relay node by [@stygmate](https://github.com/stygmate) in [#570](https://github.com/strawberry-graphql/strawberry-django/pull/570)
* fix: Fix nested pagination/filtering/ordering not working when "only optimization" is disabled by [@aprams](https://github.com/aprams) in [#569](https://github.com/strawberry-graphql/strawberry-django/pull/569)

0.46.0 - 2024-06-29
-------------------

## What's Changed
* feat: Add support for auto mapping of ArrayFields by [@bellini666](https://github.com/bellini666) in [#567](https://github.com/strawberry-graphql/strawberry-django/pull/567)
* fix: Set files early on mutations to allow clean methods to validate them by [@bellini666](https://github.com/bellini666) in [#566](https://github.com/strawberry-graphql/strawberry-django/pull/566)
* fix: Make sure the optimizer calls the type's `get_queryset` for nested lists/connections by [@bellini666](https://github.com/bellini666) in [#568](https://github.com/strawberry-graphql/strawberry-django/pull/568)

0.45.0 - 2024-06-27
-------------------

## What's Changed
* Generated fields type resolution by [@Mapiarz](https://github.com/Mapiarz) in [#565](https://github.com/strawberry-graphql/strawberry-django/pull/565)

0.44.2 - 2024-06-17
-------------------

## What's Changed
* docs: wrong typo on filter on fruitfilter by [@OdysseyJ](https://github.com/OdysseyJ) in [#555](https://github.com/strawberry-graphql/strawberry-django/pull/555)
* docs: Remove officially unmaintained project by [@Eraldo](https://github.com/Eraldo) in [#557](https://github.com/strawberry-graphql/strawberry-django/pull/557)
* test: Add some tests to ensure Interfaces can be properly optimized by [@bellini666](https://github.com/bellini666) in [#554](https://github.com/strawberry-graphql/strawberry-django/pull/554)
* fix: Extract interface definition in optimizer to fix django-polymorphic by [@ManiacMaxo](https://github.com/ManiacMaxo) in [#556](https://github.com/strawberry-graphql/strawberry-django/pull/556)

0.44.1 - 2024-06-12
-------------------

## What's Changed
* fix: fix optimized nested connections failing to access totalCount by [@bellini666](https://github.com/bellini666) and [@Eraldo](https://github.com/Eraldo) in [#553](https://github.com/strawberry-graphql/strawberry-django/pull/553)

0.44.0 - 2024-06-10
-------------------

## What's Changed

* feat: Nested optimization for lists and connections by [@bellini666](https://github.com/bellini666) in [#540](https://github.com/strawberry-graphql/strawberry-django/pull/540)

This releases finally enables the highly anticipated nested optimization for lists and connections 🚀

What does that mean? Remember that when trying to retrieve a relation list inside another type and also trying to filter/order/paginate, that would cause n+1 issues because it would force the prefetched list to be thrown away? Well, not anymore after this release! 😊

In case you find any issues with this, please let us know by registering an issue with as much information as possible on how to reproduce the issue.

Note that even though this is enabled by default, nested optimizations can be disabled by passing `enabled_nested_relations_prefetch=False` when initializing the optimizer extensions.

* Dropped support for Django versions earlier than 4.2

The nested optimization feature required features only available on Django 4.2+.

To be able to implement it, and also considering that [django itself recommended dropping support for those versions](https://docs.djangoproject.com/en/5.0/releases/5.0/#third-party-library-support-for-older-version-of-django), from now on this lib requires Django 4.2+

0.43.0 - 2024-06-07
-------------------

## What's Changed
* Added `export-schema` command to Docs by [@Ckk3](https://github.com/Ckk3) in [#546](https://github.com/strawberry-graphql/strawberry-django/pull/546)
* fix: Fix specialized connection aliases missing filters/ordering by [@bellini666](https://github.com/bellini666) in [#547](https://github.com/strawberry-graphql/strawberry-django/pull/547)

NOTE: Even though this only contains a bug fix, I decided to do a minor release because the fix is bumping the minimum required version of `strawberry-graphql` itself to 0.234.2.

0.42.0 - 2024-05-30
-------------------

## What's Changed
* refactor: Use graphql-core's collect_sub_fields instead of our own implementation by [@bellini666](https://github.com/bellini666) in [#537](https://github.com/strawberry-graphql/strawberry-django/pull/537)

0.41.1 - 2024-05-26
-------------------

## What's changed

* fix: Move Info out of the TYPE_CHECKING block to prevent a warning (https://github.com/strawberry-graphql/strawberry-django/commit/4e8c458b1a6c546af705e797d80edf48ca74d693)

0.41.0 - 2024-05-26
-------------------

## What's Changed
* docs: Fix typo by [@Eraldo](https://github.com/Eraldo) in [#531](https://github.com/strawberry-graphql/strawberry-django/pull/531)
* feat: Add setting DEFAULT_PK_FIELD_NAME by [@noamsto](https://github.com/noamsto) in [#446](https://github.com/strawberry-graphql/strawberry-django/pull/446)
* fix: Fix AttributeError when using optimizer and prefetch_related by [@jacobwegner](https://github.com/jacobwegner) in [#533](https://github.com/strawberry-graphql/strawberry-django/pull/533)

0.40.0 - 2024-05-11
-------------------

## What's Changed
* feat: Avoid calling Type.get_queryset method more than once by [@bellini666](https://github.com/bellini666) in (https://github.com/strawberry-graphql/strawberry-django/commit/690551374053760903d70c6d267e73a64c6ad282)
* test(listconnectionwithtotalcount): check the number of SQL queries when only fetching totalCount by [@euriostigue](https://github.com/euriostigue) in [#525](https://github.com/strawberry-graphql/strawberry-django/pull/525)
* fix(optimizer): handle existing select_related in querysets by [@taobojlen](https://github.com/taobojlen) in [#515](https://github.com/strawberry-graphql/strawberry-django/pull/515)

0.39.2 - 2024-04-25
-------------------

## What's Changed
* fix: Delete mutation should not throw error if no objects in filterset by [@keithhackbarth](https://github.com/keithhackbarth) in [#522](https://github.com/strawberry-graphql/strawberry-django/pull/522)

0.39.1 - 2024-04-21
-------------------

## What's changed

* fix: fix annotations inheritance override for python 3.8/3.9

0.39.0 - 2024-04-21
-------------------

## What's changed

* feat: support for strawberry 0.227.1+

0.38.0 - 2024-04-20
-------------------

## What's Changed
* feat: Ability to use custom field_cls for connections and nodes ([#517](https://github.com/strawberry-graphql/strawberry-django/pull/517))
* Fix typos in filtering documentation by [@cdroege](https://github.com/cdroege) in [#520](https://github.com/strawberry-graphql/strawberry-django/pull/520)

0.37.1 - 2024-04-14
-------------------

## What's Changed
* Fixing Docs Typo by [@drewbeno1](https://github.com/drewbeno1) in [#513](https://github.com/strawberry-graphql/strawberry-django/pull/513)
* fix: fix debug toolbar when used with apollo_sandbox ide ([#514](https://github.com/strawberry-graphql/strawberry-django/pull/514))
* fix: fix debug toolbar running on ASGI and Python 3.12

0.37.0 - 2024-04-01
-------------------

## What's Changed
* feat: filter_field optional value resolution by [@Kitefiko](https://github.com/Kitefiko) in [#510](https://github.com/strawberry-graphql/strawberry-django/pull/510)

0.36.0 - 2024-03-30
-------------------

## What's Changed
* feat: properly resolve `_id` fields to `ID` (https://github.com/strawberry-graphql/strawberry-django/issues/506)

0.35.1 - 2024-03-19
-------------------

## What's Changed
* fix: async with new filter API (assert queryset is wrong) by [@devkral](https://github.com/devkral) in [#504](https://github.com/strawberry-graphql/strawberry-django/pull/504)

0.35.0 - 2024-03-18
-------------------

## 🚀  Highlights (contains **BREAKING CHANGES**)

This release contains a major refactor of how filters and ordering works with this library (https://github.com/strawberry-graphql/strawberry-django/pull/478).

Thank you very much for this excellent work [@Kitefiko](https://github.com/Kitefiko) 😊

Some distinctions between the new API and the old API:

### Filtering

* The previously deprecated `NOT` filters with a leading `n` were removing, `NOT` is the only negation option from now on
* New `DISTINCT: Boolean` option to call `.distinct()` in the resulting QuerySet: https://strawberry-graphql.github.io/strawberry-django/guide/filters/#and-or-not-distinct
* Custom filters can be defined using a method with the `@strawberry_django.filter_field` decorator: https://strawberry-graphql.github.io/strawberry-django/guide/filters/#custom-filter-methods
* The default filter method can be overriden also by using a `@strawberry_django.filter_field` decorator: https://strawberry-graphql.github.io/strawberry-django/guide/filters/#overriding-the-default-filter-method
* Lookups have been separated into multiple types to make sure the API is not exposing an invalid lookup for a given attribute (e.g. trying to filter a `BooleanField` by `__range`): https://strawberry-graphql.github.io/strawberry-django/guide/filters/#generic-lookup-reference

**_IMPORTANT NOTE_**: If you find any issues and/or can't migrate your codebase yet, the old behaviour can still be achieved by setting `USE_DEPRECATED_FILTERS=True` in your django settings: https://strawberry-graphql.github.io/strawberry-django/guide/filters/#legacy-filtering

Also, make sure to [report any issues](https://github.com/strawberry-graphql/strawberry-django/issues/new/choose) you find with the new API.

### Ordering

* It is now possible to define custom ordering methods: https://strawberry-graphql.github.io/strawberry-django/guide/ordering/#custom-order-methods
* The `Ordering` enum have 4 more options: `ASC_NULLS_FIRST`, `ASC_NULLS_LAST`, `DESC_NULLS_FIRST` and `DESC_NULLS_LAST`: https://strawberry-graphql.github.io/strawberry-django/guide/ordering/#ordering
* The default order method can now be overridden for the entire resolution: https://strawberry-graphql.github.io/strawberry-django/guide/ordering/#overriding-the-default-order-method

There are no breaking changes in the new ordering API, but please [report any issues](https://github.com/strawberry-graphql/strawberry-django/issues/new/choose) you find when using it.

0.34.0 - 2024-03-16
-------------------

## What's Changed
* Fix `_perm_cache` processing by [@vecchp](https://github.com/vecchp) in [#498](https://github.com/strawberry-graphql/strawberry-django/pull/498)
* feat: Add support for generated enums in mutation input by [@cngai](https://github.com/cngai) in [#497](https://github.com/strawberry-graphql/strawberry-django/pull/497)

0.33.0 - 2024-03-05
-------------------

## What's Changed
* chore: update and improve github workflows by [@bellini666](https://github.com/bellini666) in [#492](https://github.com/strawberry-graphql/strawberry-django/pull/492)
* fix: use str() to trigger eventual django's gettext_lazy string by [@fabien-michel](https://github.com/fabien-michel) in [#493](https://github.com/strawberry-graphql/strawberry-django/pull/493)
* Fix auto enum value allowed chars by [@fabien-michel](https://github.com/fabien-michel) in [#494](https://github.com/strawberry-graphql/strawberry-django/pull/494)

0.32.2 - 2024-02-27
-------------------

## What's Changed
* Add py.typed marker for mypy by [@pm-incyan](https://github.com/pm-incyan) in [#486](https://github.com/strawberry-graphql/strawberry-django/pull/486)
* fix: OneToManyInput saves and runs validation on foreign key [#487](https://github.com/strawberry-graphql/strawberry-django/pull/487) by [@keithhackbarth](https://github.com/keithhackbarth) in [#490](https://github.com/strawberry-graphql/strawberry-django/pull/490)

0.32.0 - 2024-02-19
-------------------

## What's Changed
* Expose pagination api publicly by [@fireteam99](https://github.com/fireteam99) in [#476](https://github.com/strawberry-graphql/strawberry-django/pull/476)
* Fix permissioned pagination by [@vecchp](https://github.com/vecchp) in [#480](https://github.com/strawberry-graphql/strawberry-django/pull/480)
* feat: allow extensions to prevent results from being fetched by [@bellini666](https://github.com/bellini666) in [#481](https://github.com/strawberry-graphql/strawberry-django/pull/481)

0.31.0 - 2024-02-07
-------------------

## What's Changed
* chore: Rename all links to the new repository name by [@bellini666](https://github.com/bellini666) in [#477](https://github.com/strawberry-graphql/strawberry-django/pull/477)
* fix: cache definitions in optimizer by [@yergom](https://github.com/yergom) in [#474](https://github.com/strawberry-graphql/strawberry-django/pull/474)

0.30.1 - 2024-02-05
-------------------

## What's Changed
* validate files at dummy-instance level by [@sdobbelaere](https://github.com/sdobbelaere) in [#469](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/469)

0.30.0 - 2024-01-27
-------------------

## What's Changed
* fix: fix files not being saved on create mutation by [@bellini666](https://github.com/bellini666) in [#464](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/464)
* feat(optimizer): Do not defer select_related fields if no only was specified by [@bellini666](https://github.com/bellini666) in [#465](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/465)
* fix: Return `null` on empty files/images by [@bellini666](https://github.com/bellini666) in [#466](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/466)

0.29.0 - 2024-01-23
-------------------

## What's Changed
* Documentation improvements by [@thclark](https://github.com/thclark) in [#456](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/456)
* fix(docs): Add missing import to resolver snippet by [@lewisjared](https://github.com/lewisjared) in [#457](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/457)
* Allow updates of nested fields by [@tokr-bit](https://github.com/tokr-bit) in [#449](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/449)

0.28.3 - 2023-12-23
-------------------

## What's Changed
* fix(docs): Standardising the use of strawberry_django throughout the documentation. by [@ArcD7](https://github.com/ArcD7) in [#440](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/440)
* Fix code example on updating `field_type_map`. by [@alimony](https://github.com/alimony) in [#441](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/441)
* fix: support for fields using async only extensions by [@bellini666](https://github.com/bellini666) in [#444](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/444)

0.28.2 - 2023-12-08
-------------------

## What's Changed
* fix: HasPerm on async fields, fix missing query in another test by [@devkral](https://github.com/devkral) in [#437](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/437)
* fix(docs): resolvers.md strawberry_django import by [@hkfi](https://github.com/hkfi) in [#436](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/436)

0.28.1 - 2023-12-06
-------------------

## What's Changed
* fix: really push OR, AND and NOT to the end by [@devkral](https://github.com/devkral) in [#435](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/435)

0.28.0 - 2023-12-06
-------------------

## What's changed

* Official support for Django 5.0

0.27.0 - 2023-12-04
-------------------

## What's Changed
* Fix: ordering when dealing with camelCased field by [@he0119](https://github.com/he0119) in [#430](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/430)
* Guarantee 'AND', 'OR', and 'NOT' filter fields get evaluated last by … by [@TWeidi](https://github.com/TWeidi) in [#424](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/424)

0.26.0 - 2023-11-29
-------------------

## What's Changed
* Login and CurrentUser queries yield broken responses by [@sdobbelaere](https://github.com/sdobbelaere) in [#421](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/421)

0.25.0 - 2023-11-18
-------------------

## What's Changed
* fix small errata by [@jalvarezz13](https://github.com/jalvarezz13) in [#419](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/419)
* Refactor create method to ensure proxy-model compatibility by [@sdobbelaere](https://github.com/sdobbelaere) in [#394](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/394)

0.24.4 - 2023-11-17
-------------------

## What's Changed
* Fix typing issues by [@patrick91](https://github.com/patrick91) in [#418](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/418)

0.24.3 - 2023-11-15
-------------------

## What's Changed
* [pre-commit.ci] pre-commit autoupdate by [@pre-commit-ci](https://github.com/pre-commit-ci) in [#416](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/416)
* perf: cache nested import of get_user_or_annonymous to improve performance by [@bellini666](https://github.com/bellini666) in [#417](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/417)

0.24.2 - 2023-11-13
-------------------

## What's Changed
* fix: make sure custom fields are kept during inheritance by [@bellini666](https://github.com/bellini666) in [#415](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/415)

0.24.1 - 2023-11-07
-------------------

## What's Changed
* fix: Use _RESOLVER_TYPE as the type for the resolver on field, so the… by [@guizesilva](https://github.com/guizesilva) in [#412](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/412)

0.24.0 - 2023-11-07
-------------------

## What's Changed
* feat: Enforce validation for updating nested relations by [@tokr-bit](https://github.com/tokr-bit) in [#405](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/405)
* feat: support for strawberry 0.212.0+ by [@bellini666](https://github.com/bellini666) in [#410](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/410)

0.23.0 - 2023-11-05
-------------------

## What's Changed
* docs: Fix typos in optimization examples by [@sjdemartini](https://github.com/sjdemartini) in [#406](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/406)
* docs: Fix typos in object-level Permissions documentation by [@sjdemartini](https://github.com/sjdemartini) in [#407](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/407)
* fix: keep ordering sequence by [@bellini666](https://github.com/bellini666) in [#409](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/409)

0.22.0 - 2023-10-30
-------------------

## What's Changed
* Fixed Documentation issue [#390](https://github.com/strawberry-graphql/strawberry-django/pull/390): added explanation of the error and PYTHON_CONFIGURE_OPTS: a little bit verbose, but maybe will save someone time and possibly add contributors to the project by [@thepapermen](https://github.com/thepapermen) in [#392](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/392)
* docs: Added strawberry-django-extras to community-projects.md by [@m4riok](https://github.com/m4riok) in [#395](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/395)
* [pre-commit.ci] pre-commit autoupdate by [@pre-commit-ci](https://github.com/pre-commit-ci) in [#400](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/400)
* chore: migrate from black to ruff-formatter by [@bellini666](https://github.com/bellini666) in [#403](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/403)
* compatibility ASGI/websockets get_request, login and logout by [@sdobbelaere](https://github.com/sdobbelaere) in [#393](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/393)

0.21.0 - 2023-10-11
-------------------

## What's Changed
* chore: Update docs to include changes to partial behavior by [@whardeman](https://github.com/whardeman) in [#385](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/385)
* Docs improvement Subscriptions by [@sdobbelaere](https://github.com/sdobbelaere) in [#376](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/376)
* New Feature: Optional custom key_attr to that can be used instead of id (pk) in to access model in Django UD mutations (Issue [#348](https://github.com/strawberry-graphql/strawberry-django/pull/348)) by [@thepapermen](https://github.com/thepapermen) in [#387](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/387)

0.20.3 - 2023-10-09
-------------------

## What's changed

* fix: fix a regression when checking permissions for an async resolver

0.20.2 - 2023-10-09
-------------------

## What's changed

* fix: ensure permissions' resolve_for_user get safely resolved inside async contexts

0.20.1 - 2023-10-06
-------------------

## What's Changed
* FIX: DEBUG_TOOLBAR_CONFIG consideration by [@bpeterman](https://github.com/bpeterman) in [#384](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/384)

0.20.0 - 2023-10-02
-------------------

## What's Changed
* feat: support for python 3.12 by [@bellini666](https://github.com/bellini666) in [#359](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/359)

0.19.0 - 2023-10-01
-------------------

## What's Changed
* feat: deprecate nSomething in favor of using NOT by [@bellini666](https://github.com/bellini666) in [#381](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/381)
* Fix: DjangoOptimizerExtension corrupts nested objects' fields' prefetch objects by [@aprams](https://github.com/aprams) in [#380](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/380)

0.18.0 - 2023-09-28
-------------------

## What's Changed
* Support annotate parameter in field to allow ORM annotations by [@fjsj](https://github.com/fjsj) in [#377](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/377)

0.17.4 - 2023-09-25
-------------------

## What's Changed
* Exclude id from model fields to avoid overriding the id: type by [@sdobbelaere](https://github.com/sdobbelaere) in [#373](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/373)

0.17.3 - 2023-09-21
-------------------

## What's Changed
* [pre-commit.ci] pre-commit autoupdate by [@pre-commit-ci](https://github.com/pre-commit-ci) in [#365](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/365)
* Update relay.md to working example by [@sdobbelaere](https://github.com/sdobbelaere) in [#368](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/368)
* Expose disable_optimization argument on by [@Mapiarz](https://github.com/Mapiarz) in [#370](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/370)

0.17.2 - 2023-09-15
-------------------

## What's Changed
* Support inList and nInList lookup in filters on enum by [@cpontvieux-systra](https://github.com/cpontvieux-systra) in [#363](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/363)

0.17.1 - 2023-09-12
-------------------

## What's Changed
* fix: Update related objects with unique_together by [@zvyn](https://github.com/zvyn) in [#362](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/362)

0.17.0 - 2023-09-11
-------------------

## What's Changed
* feat: Add ValidationError code to OperationMessage by [@zvyn](https://github.com/zvyn) in [#358](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/358)
* Docs on Mutations: Fixed issue with relay.NodeInput not existing, imported NodeInput from strawberry_django instead by [@thepapermen](https://github.com/thepapermen) in [#353](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/353)
* [pre-commit.ci] pre-commit autoupdate by [@pre-commit-ci](https://github.com/pre-commit-ci) in [#355](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/355)
* docs: fix sample code on 'Serving the API' by [@miyashiiii](https://github.com/miyashiiii) in [#357](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/357)

0.16.1 - 2023-08-31
-------------------

## What's Changed
* [pre-commit.ci] pre-commit autoupdate by [@pre-commit-ci](https://github.com/pre-commit-ci) in [#332](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/332)
* Fix typo in optimizer docs for `strawberry.django.type` annotation by [@fireteam99](https://github.com/fireteam99) in [#334](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/334)
* Adds tip regarding automatic single query filter generation to docs by [@fireteam99](https://github.com/fireteam99) in [#341](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/341)
* [pre-commit.ci] pre-commit autoupdate by [@pre-commit-ci](https://github.com/pre-commit-ci) in [#342](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/342)
* [pre-commit.ci] pre-commit autoupdate by [@pre-commit-ci](https://github.com/pre-commit-ci) in [#350](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/350)
* refactor: strawberry.union is deprecated, use `Annotated` instead by [@bellini666](https://github.com/bellini666) in [#347](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/347)
* Unwrap django lazy objects in mutation resolvers by [@ryanprobus](https://github.com/ryanprobus) in [#338](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/338)

0.16.0 - 2023-08-02
-------------------

## What's Changed
* feat: support strawberry 0.199.0+ by [@bellini666](https://github.com/bellini666) in [#326](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/326)

0.15.0 - 2023-07-31
-------------------

## What's changed

* feat: drop python 3.7 support, which EOLed on June 2023, following strawberry's 0.198.0 release
* refactor: make sure to not insert duplicate permission directives to the field

0.14.1 - 2023-07-29
-------------------

## What's Changed
* refactor: make sure to also call the type's get_queryset when retrieving nodes for connection or a list of nodes
* Update mutations.md by [@baseplate-admin](https://github.com/baseplate-admin) in [#319](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/319)
* [pre-commit.ci] pre-commit autoupdate by [@pre-commit-ci](https://github.com/pre-commit-ci) in [#321](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/321)

0.14.0 - 2023-07-19
-------------------

## What's Changed
* filters support 'NOT' 'AND' 'OR' by [@star2000](https://github.com/star2000) in [#313](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/313)
* feat: make sure to run the type's `get_queryset` when one is defined on resolve_model_node ([#316](https://github.com/strawberry-graphql/strawberry-django/pull/316))

0.13.1 - 2023-07-19
-------------------

## What's Changed
* Fix TypeError with IntegerChoices and Add Tests for Enum Conversion without django_choices_field by [@miyashiiii](https://github.com/miyashiiii) in [#314](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/314)

0.13.0 - 2023-07-17
-------------------

## What's Changed
* docs: change one occurence of select_related to prefetch_related by [@Wartijn](https://github.com/Wartijn) in [#306](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/306)
* fix: fix an issue where non dataclass annotations where being injected as fields on input types by [@bellini666](https://github.com/bellini666) in [#310](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/310)
* Add new keywords "fields" and "exclude" to type decorator for auto-population of Django model fields by [@coleshaw](https://github.com/coleshaw) in [#293](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/293)
* fix: fix resolving optional fields based on reverse one-to-one relations by [@bellini666](https://github.com/bellini666) in [#309](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/309)
* fix: default pagination/filters/order to UNSET for fields ([#257](https://github.com/strawberry-graphql/strawberry-django/pull/257))

0.12.0 - 2023-07-13
-------------------

## What's Changed
* refactor!: use a setting to decide if we should map fields to relay types or not by [@bellini666](https://github.com/bellini666) in [#302](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/302)

NOTE: If you are using relay integration in all your types, you probably will want to set `MAP_AUTO_ID_AS_GLOBAL_ID=True` in your [strawberry django settings](https://strawberry-graphql.github.io/strawberry-graphql-django/guide/settings/) to make sure `auto` gets mapped properly to `GlobalID` on types and filters.

0.11.0 - 2023-07-12
-------------------

## What's Changed
* feat: add command export schema by [@menegasse](https://github.com/menegasse) in [#299](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/299)
* feat: expose `interface` on strawberry_django/__init__.py by [@bellini666](https://github.com/bellini666) in [#300](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/300)

0.10.7 - 2023-07-12
-------------------

## What's Changed
* [pre-commit.ci] pre-commit autoupdate by [@pre-commit-ci](https://github.com/pre-commit-ci) in [#291](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/291)
* fix: pass **kwargs to the type's `get_queryset` when defined by [@bellini666](https://github.com/bellini666) in [#295](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/295)
* Fix missing model docstring crash by [@Mapiarz](https://github.com/Mapiarz) in [#297](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/297)
* docs: update absolute path to relative in markdown file by [@miyashiiii](https://github.com/miyashiiii) in [#296](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/296)

0.10.6 - 2023-07-10
-------------------

## What's Changed
* Fixed typo __dic__ by [@selvarajrajkanna](https://github.com/selvarajrajkanna) in [#290](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/290)

0.10.5 - 2023-07-08
-------------------

## What's Changed
* Handle Django GENERATE_ENUMS_FROM_CHOICES with strawberry.auto by [@pcraciunoiu](https://github.com/pcraciunoiu) in [#286](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/286)

0.10.4 - 2023-07-08
-------------------

## What's Changed
* docs: tweak links to work with non-root path for hosting by [@DavidLemayian](https://github.com/DavidLemayian) in [#283](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/283)
* Typo fix in documentation by [@paltman](https://github.com/paltman) in [#285](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/285)
* Remove usage of `concrete_of` by [@patrick91](https://github.com/patrick91) in [#287](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/287)

0.10.3 - 2023-07-06
-------------------

## What's changed

* fix: make sure field_name overriding is not ignored when querying data ([#282](https://github.com/strawberry-graphql/strawberry-django/pull/282))
* fix: the type's queryset doesn't receive **kwarg
* fix: make sure the type's get_queryset gets called for resolved coroutines ([#281](https://github.com/strawberry-graphql/strawberry-django/pull/281))
* chore: expose missing input_mutation in __init__ file
* docs: fix some documentation examples

0.10.2 - 2023-07-05
-------------------

## What's Changed
* fix: reset annotation cache to fix some inheritance issues when using `strawberry>=0.192.2` by [@bellini666](https://github.com/bellini666) in [#278](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/278)

0.10.1 - 2023-07-05
-------------------

## What's Changed
* fix: do not import anything from `strawberry.django` that is not in this lib by [@bellini666](https://github.com/bellini666) in [#277](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/277)

0.10.0 - 2023-07-05
-------------------

## Highlights

This release is a major milestone for strawberry-django. Here are some of its highlights:

* The [strawberry-django-plus](https://github.com/blb-ventures/strawberry-django-plus) lib was finally [merged](https://github.com/strawberry-graphql/strawberry-graphql-django/issues/139) into this lib, meaning all the extra features it provides are available directly in here. strawberry-django-plus is being deprecated and the development of its features is going to continue here. Here is a quick summary of all the features ported from it:
  * The query optimizer extension
  * The relay integration (based on the new official relay support from strawberry)
  * Enum integration with [django-choices-field](https://github.com/bellini666/django-choices-field) and auto generation from fields with choices
  * Lots of improvements to mutations, allowing CUD mutations to handle nested creation/updating/etc
  * The permissioned resolvers, designed as field extensions now instead of the custom schema directives it used
* All the API has been properly typed, meaning that type checkers should be able to properly validate calls to `strawberry_django.type(...)`/`strawberry_django.field(...)`/etc
* The [docs](https://strawberry-graphql.github.io/strawberry-graphql-django/) have been updated with all the new features
* A major performance improvement: Due to all the refactoring and improvements, some personal benchmarks show a performance improvement of around **10x** when comparing the `v0.9.5` and **8x** when comparing to `strawberry-django-plus`

## Changes

* refactor!: overall revamp of the type/field code and typing improvements by [@bellini666](https://github.com/bellini666) in [#265](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/265)
* feat: relay integration by [@bellini666](https://github.com/bellini666) in [#267](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/267)
* feat: ModelProperty descriptor by [@bellini666](https://github.com/bellini666) in [#268](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/268)
* feat: query optimizer extension by [@bellini666](https://github.com/bellini666) in [#271](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/271)
* feat: enum integration by [@bellini666](https://github.com/bellini666) in [#270](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/270)
* feat: improved mutations by [@bellini666](https://github.com/bellini666) in [#272](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/272)
* feat: permissions extensions using the django's permissioning system by [@bellini666](https://github.com/bellini666) in [#273](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/273)
* docs: document all new features from this lib and improve existing ones by [@bellini666](https://github.com/bellini666) in [#274](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/274)

0.9.5 - 2023-06-15
-------------------

## What's Changed
* add .DS_Store to gitignore by [@capital-G](https://github.com/capital-G) in [#248](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/248)
* Add kwargs to the documentation about get_queryset by [@cdroege](https://github.com/cdroege) in [#250](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/250)
* Update test matrix to include django 4.2 by [@kwongtn](https://github.com/kwongtn) in [#253](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/253)
* chore: migrate from flake8/isort to ruff by [@bellini666](https://github.com/bellini666) in [#237](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/237)
* [pre-commit.ci] pre-commit autoupdate by [@pre-commit-ci](https://github.com/pre-commit-ci) in [#259](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/259)
* add strawberry.relay tests, fix compatibility with relay, fix other issues by [@devkral](https://github.com/devkral) in [#260](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/260)

0.9.4 - 2023-04-03
-------------------

## What's changed

* refactor: replace Extension by SchemaExtension as required by strawberry 0.160.0+
* fix: do not add filters to non list fields (thanks [@g-as](https://github.com/g-as) for reporting this regression)

0.9.3 - 2023-04-02
-------------------

## What's Changed
* Update test django version from 4.2a1 to 4.2b1 by [@kwongtn](https://github.com/kwongtn) in [#241](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/241)
* feature: backporting django-debug-toolbar from strawberry-django-plus by [@frleb](https://github.com/frleb) in [#239](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/239)
* refactor: do not insert `pk` arguments inside non root fields by [@bellini666](https://github.com/bellini666) in [#246](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/246)

0.9.2 - 2023-02-04
-------------------

## What's changed

* chore: do not limit django/strawberry upper bound versions

0.9.1 - 2023-02-03
-------------------

## What's Changed
* Add django 4.0,4.2 to tests & updated minor versions by [@kwongtn](https://github.com/kwongtn) in [#228](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/228)
* Fix private field handling by [@devkral](https://github.com/devkral) in [#231](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/231)

0.9 - 2023-01-14
-------------------

## What's Changed
* fix(typo): Fix typo in table of contents by [@rennerocha](https://github.com/rennerocha) in [#216](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/216)
* removed `django-filter` from pyproject.toml, added tests matrix by [@nrbnlulu](https://github.com/nrbnlulu) in [#219](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/219)
* Add actionlint for GitHub Actions files by [@kwongtn](https://github.com/kwongtn) in [#221](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/221)
* Fix django version matrix. by [@nrbnlulu](https://github.com/nrbnlulu) in [#222](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/222)
* Geos fields query & mutation support by [@kwongtn](https://github.com/kwongtn) in [#213](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/213)
* Started docs for query by [@ccsv](https://github.com/ccsv) in [#147](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/147)

0.8.2 - 2022-11-16
-------------------

## What's Changed
* make pk argument required when querying single object by [@stygmate](https://github.com/stygmate) in [#214](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/214)

0.8.1 - 2022-11-10
-------------------

## What's Changed
* fix: Fix resolver annotation resolution by [@bellini666](https://github.com/bellini666) in [#212](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/212)

0.8 - 2022-11-06
-------------------

## What's Changed
* [pre-commit.ci] pre-commit autoupdate by [@pre-commit-ci](https://github.com/pre-commit-ci) in [#203](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/203)
* Change how we set the default annotation by [@patrick91](https://github.com/patrick91) in [#206](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/206)

0.7.1 - 2022-10-28
-------------------

## What's Changed
* fix: Prevent memory leaks when checking if the search method accepts an info keyword
* [pre-commit.ci] pre-commit autoupdate by [@pre-commit-ci](https://github.com/pre-commit-ci) in [#198](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/198)
* Updates documentation for `get_queryset` by [@fireteam99](https://github.com/fireteam99) in [#199](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/199)
* Update pagination.md by [@fabien-michel](https://github.com/fabien-michel) in [#202](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/202)
* [pre-commit.ci] pre-commit autoupdate by [@pre-commit-ci](https://github.com/pre-commit-ci) in [#201](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/201)
0.7 - 2022-10-16
-------------------

## What's Changed
* Pass info for generic filter type by [@kwongtn](https://github.com/kwongtn) in [#197](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/197)

0.6 - 2022-10-11
-------------------

## What's Changed
* [pre-commit.ci] pre-commit autoupdate by [@pre-commit-ci](https://github.com/pre-commit-ci) in [#192](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/192)
* Implementing filter, order and pagination in `StrawberryDjangoField` super classes by [@ManiacMaxo](https://github.com/ManiacMaxo) in [#193](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/193)
* Allow passing info in filters by [@kwongtn](https://github.com/kwongtn) in [#191](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/191)

0.5.4 - 2022-10-10
-------------------

## What's Changed
* import TypedDict from typing_extensions for Python 3.7 by [@whardeman](https://github.com/whardeman) in [#189](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/189)
* Fix demo app by [@moritz89](https://github.com/moritz89) in [#190](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/190)
* fix: get_queryset sends self in fields.py which it shouldnt by [@deshk04](https://github.com/deshk04) in [#188](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/188)

0.5.3 - 2022-10-01
-------------------

## What's Changed
* [pre-commit.ci] pre-commit autoupdate by [@pre-commit-ci](https://github.com/pre-commit-ci) in [#178](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/178)
* Fix mutations and filtering for when using strawberry-graphql >=0.132.1 by [@jkimbo](https://github.com/jkimbo) in [#183](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/183)
* Broaden is_strawberry_django_field to support custom field classes by [@benhowes](https://github.com/benhowes) in [#185](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/185)

0.5.2 - 2022-09-28
-------------------

## What's Changed
* Pin strawberry-graphql to <0.132.1 by [@jkimbo](https://github.com/jkimbo) in [#184](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/184)

0.5.1 - 2022-09-12
-------------------

## What's changed

* [fix: Only append order to the resolver if it is a list](https://github.com/strawberry-graphql/strawberry-graphql-django/commit/5d85c4b43842cb401506c86954a33e94251e53c8)
0.5 - 2022-09-10
-------------------

## What's Changed
* Update docs link in README by [@q0w](https://github.com/q0w) in [#154](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/154)
* Documentation for overriding the field class by [@benhowes](https://github.com/benhowes) in [#158](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/158)
* fix: Raise NotImplementedError on unknown Django fields by [@noelleleigh](https://github.com/noelleleigh) in [#161](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/161)
* Add many type hints by [@noelleleigh](https://github.com/noelleleigh) in [#162](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/162)
* adding installation with pip by [@sisocobacho](https://github.com/sisocobacho) in [#166](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/166)
* feat: Use Django textual metadata in GraphQL  by [@noelleleigh](https://github.com/noelleleigh) in [#160](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/160)
* Update pagination.md by [@tanaydin](https://github.com/tanaydin) in [#170](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/170)
* Fix field ordering inheritance by [@DanielHuisman](https://github.com/DanielHuisman) in [#176](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/176)
* fix(doc): update mkdocs.yml to point to correct branch by [@DavidLemayian](https://github.com/DavidLemayian) in [#175](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/175)
0.4 - 2022-07-09
-------------------

## What's Changed
* Update docs language and formatting by [@augustebaum](https://github.com/augustebaum) in [#124](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/124)
* feature: allow overriding field class by [@benhowes](https://github.com/benhowes) in [#135](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/135)
* Site for docs by [@nrbnlulu](https://github.com/nrbnlulu) in [#140](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/140)
* feat: link JSONField to strawberry.scalars.JSON by [@FlickerSoul](https://github.com/FlickerSoul) in [#144](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/144)
* [pre-commit.ci] pre-commit autoupdate by [@pre-commit-ci](https://github.com/pre-commit-ci) in [#141](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/141)

0.3.1 - 2022-06-29
-------------------

## What's Changed
* docs: document how to use a custom filter logic by [@devkral](https://github.com/devkral) in [#116](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/116)
* fixed various typos by [@g-as](https://github.com/g-as) in [#118](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/118)
* Change order of inheritance for `StrawberryDjangoField` by [@hiporox](https://github.com/hiporox) in [#122](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/122)
* [pre-commit.ci] pre-commit autoupdate by [@pre-commit-ci](https://github.com/pre-commit-ci) in [#123](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/123)
* feat: allow Enums to work with FilterLookup by [@hiporox](https://github.com/hiporox) in [#126](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/126)
* [pre-commit.ci] pre-commit autoupdate by [@pre-commit-ci](https://github.com/pre-commit-ci) in [#127](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/127)
* fix: pass through more field attributes by [@benhowes](https://github.com/benhowes) in [#129](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/129)
* fix: resolve `ManyToManyRel` and `ManyToOneRel` as non-null lists by [@FlickerSoul](https://github.com/FlickerSoul) in [#131](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/131)
0.3 - 2022-05-23
-------------------

## What's Changed
* Feature: Register mutation by [@NeoLight1010](https://github.com/NeoLight1010) in [#45](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/45)
* Fix filtering in `get_queryset` of types with enabled pagination by [@illia-v](https://github.com/illia-v) in [#60](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/60)
* Add permissions to django mutations by [@wellzenon](https://github.com/wellzenon) in [#53](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/53)
* Fix a bug related to creating users with unhashed passwords by [@illia-v](https://github.com/illia-v) in [#62](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/62)
* pre-commit config file and fixes by [@la4de](https://github.com/la4de) in [#68](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/68)
* Clean deprecated API by [@la4de](https://github.com/la4de) in [#69](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/69)
* updated the way event loop is detected in 'is_async' by [@g-as](https://github.com/g-as) in [#72](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/72)
* Fix detecting `auto` annotations when postponed evaluation is used by [@illia-v](https://github.com/illia-v) in [#73](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/73)
* Updated docs by [@ccsv](https://github.com/ccsv) in [#78](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/78)
* Fix incompatibility with Strawberry >= 0.92.0 related to interfaces by [@illia-v](https://github.com/illia-v) in [#76](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/76)
* Fixed issue with generating order args by [@jaydensmith](https://github.com/jaydensmith) in [#90](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/90)
* Update .gitignore to the python standard by [@hiporox](https://github.com/hiporox) in [#97](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/97)
* feat: add Enum support to filtering by [@hiporox](https://github.com/hiporox) in [#100](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/100)
* build: update packages by [@hiporox](https://github.com/hiporox) in [#94](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/94)
* Caching Extensions using Django Cache by [@hiporox](https://github.com/hiporox) in [#93](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/93)
* docs: filled in some missing info in the docs by [@hiporox](https://github.com/hiporox) in [#98](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/98)
* Fix ordering with custom filters by [@hiporox](https://github.com/hiporox) in [#108](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/108)
* bugfix: ignore filters argument if it is an arbitary argument by [@devkral](https://github.com/devkral) in [#115](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/115)
* Fixing Quick Start by [@akkim2](https://github.com/akkim2) in [#114](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/114)
* Fix [#110](https://github.com/strawberry-graphql/strawberry-django/pull/110) - Add **kwargs passthrough on CUD mutations, enables "description" annotation from Strawberry. by [@JoeWHoward](https://github.com/JoeWHoward) in [#111](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/111)
* Use auto from strawberry instead of define our own by [@bellini666](https://github.com/bellini666) in [#101](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/101)
* Fix filtering cannot use relational reflection fields by [@star2000](https://github.com/star2000) in [#109](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/109)
* refactor: Change the use of "is_unset" to "is UNSET" by [@bellini666](https://github.com/bellini666) in [#117](https://github.com/strawberry-graphql/strawberry-graphql-django/pull/117)