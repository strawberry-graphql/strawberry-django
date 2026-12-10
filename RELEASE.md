---
release type: patch
---

`resolve_model_node` and `resolve_model_nodes` now run the whole queryset building (including the type's `get_queryset`, permission filtering and the optimizer) in a sync context, instead of only the final fetch. This allows a custom `get_queryset` to access the database when `resolve_model_node` or `resolve_model_nodes` is called directly from an async context.
