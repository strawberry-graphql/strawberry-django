---
release type: minor
---

The optimizer now optimizes generic foreign keys:

- Their content type and object id are selected with `QuerySet.only()`. They were deferred before, so
  retrieving the related object of each instance made 2 extra queries.
- The related objects are prefetched with a `GenericPrefetch`, optimizing the selections of each type they
  can resolve to (`only()`, `select_related()`, nested prefetches and annotations) in the queryset of its
  model. Before, the whole objects were retrieved, and their relations one by one.

```python
@strawberry_django.type(models.Activity)
class ActivityType:
    verb: strawberry.auto
    target: Annotated[ArticleType | PhotoType, strawberry.union("ActivityTarget")]
```

When the queryset being optimized already has a `GenericPrefetch` for the generic foreign key, its
querysets are kept as they are, and the optimized ones are only used for the other models.
