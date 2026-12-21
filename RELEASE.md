---
release type: patch
---

Fix the return type of `strawberry_django.field`, `connection`, `offset_paginated`, `mutation` and `input_mutation` when they are used as decorators with options.

Type checkers see the field or mutation class, the same type as the decorator without options:

```python
@strawberry_django.type(models.Fruit)
class Fruit:
    name: str = strawberry_django.field(description="Name")

    @strawberry_django.field(only=["name"])
    def upper(self) -> str: ...


reveal_type(Fruit.upper)  # StrawberryDjangoField
```

Annotated attributes such as `name: str = strawberry_django.field(...)` keep their type.
