# 1. One application with a folder per feature

**Problem.** Seven people build one product in a week, and several actions must change a reservation, a
case, its history and the chat together.

**Decision.** One FastAPI application and one database. Each feature has a folder in
`backend/app/modules/` with its routes, schemas and services. All models are in one shared package,
because their links cross every feature. Services use the SQLAlchemy session directly.

**Not chosen**

- **Separate services.** Recording a delivery would need a distributed transaction.
- **Repository classes.** SQLAlchemy already is that layer. Another one would hide locks and
  transactions, which must be easy to see here.

**Cost.** Nothing stops one feature from reading another one's tables. Code review has to.
