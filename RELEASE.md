---
release type: patch
---

Fixed `DjangoListConnection.total_count` returning an incorrect count on `DISTINCT` querysets by bypassing the `_strawberry_total_count` window annotation when `distinct` is enabled.
