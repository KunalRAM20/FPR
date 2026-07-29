# Deployment and rollback

The current application is development-only. Run locally with:

```powershell
python -m pip install -r requirements.txt
python webapp/app.py
```

Run tests with:

```powershell
python -m unittest discover -s tests -v
```

There is deliberately no production command yet. Do not expose this Flask/
SQLite/local-storage build to real patients. Production work must first add
PostgreSQL migrations, managed authentication/RBAC, tenant isolation, encrypted
object storage, a background worker, externally supplied stable secrets, TLS
reverse proxy, observability, backups, and rollback-tested versioned artifacts.

Rollback must deploy the last signed application and model versions together,
verify preprocessing compatibility, keep immutable reports/audit events, and
never downgrade the database without a tested reversible migration.
