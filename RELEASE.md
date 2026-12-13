---
release type: patch
---

Django fields reuse successful lazy type lookups during schema construction. This reduces startup work for schemas with many related types.
