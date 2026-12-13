---
release type: patch
---

Ordering inputs can now inherit fields annotated with `strawberry.auto` from dataclass mixins. Both `order_type` and the original `order` decorator accept these fields.
