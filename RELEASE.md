---
release type: patch
---

The query optimizer now applies annotations and related field hints to `auth.current_user()`. Queries for ordinary user fields still reuse the authenticated user from the request.
