# ADR 0001: local modular monolith and conservative adapters

Status: accepted for Milestone 1.

Use Python 3.12+, FastAPI, Pydantic and httpx with dependency-injected transports.
Use standard-library SQLite with WAL and transactional `user_version` migrations
instead of SQLAlchemy/Alembic for the single report table. Reject newer schemas.
Future migrations will increment versions and test existing database upgrades.
Report records include an installation owner; this is not tenant authentication.

UI credentials use installation-scoped memory via a CredentialStore protocol.
Environment credentials load at process startup. Disconnect removes the in-memory
copy; the user must remove the environment variable to prevent reload on restart.
Do not store credentials in SQLite, browser storage or API responses. No keyring
claim is made. SecretStr masks object representation; it is not encryption.

HTTP adapters have fixed provider URLs, disabled redirects/proxy inheritance and
timeouts. GitHub has only GET methods. Provider catalogs are on-demand metadata
calls. Structured inference is an internal port, not exposed by the HTTP API.
No retry or provider fallback occurs in this foundation; errors fail closed and
generation failures disable that provider instance. A durable circuit breaker,
Retry-After scheduling and per-run accounting remain Milestone 2 work.

Consequences: simple offline testability and zero mandatory model cost. Search
coverage is bounded and always incomplete. A result is never marked cleared solely
because it lacks assignments. Full policy/conflict evaluation is deferred.
