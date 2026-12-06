---
release type: patch
---

Fix `offset_paginated()` fields failing to build the schema when an async-only extension, such as a
permission with an async `has_permission`, is added to them.
