# Threat model

Protected assets are identity data, clinical history, recordings, reports,
credentials, model artifacts, and audit history. Threat actors include external
attackers, curious or compromised staff, malicious tenants, and uploaded
documents/files.

Key boundaries are browser→Flask, Flask→database, Flask→local upload storage,
and application→model/parser. Principal threats are broken access control,
cross-tenant ID enumeration, CSRF/session theft, path traversal, content-type
spoofing, parser exploits, prompt injection in documents, PHI in logs, artifact
tampering, and unauthorised retraining.

Current controls are only a development safety baseline. Production requires
authenticated organisation-scoped access, non-enumerable UUIDs, TLS, secure
cookies, short sessions, rate limits, encrypted storage, malware/parser
sandboxing, secrets management, signed model registry entries, PHI-safe logs,
alerting, tested backup/restore, retention workflows, and incident response.
Uploaded text must always be treated as untrusted evidence, never instructions.
