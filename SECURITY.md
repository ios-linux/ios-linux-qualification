# Security

Use GitHub's private vulnerability reporting when available. Avoid public issues containing credentials, security-sensitive logs or exploit details.

Public qualification runs use synthetic fixtures, a read-only checkout token, pinned third-party actions and short timeouts. Public workflows avoid fork triggers, cache sharing and production credentials. Retain only allowlisted diagnostics and synthetic outputs. Review release provenance, package contents, required privileges and licenses before executing a new installer or binary.
