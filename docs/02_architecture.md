# Request path

```text
Local named account + report + optional confirmed occurrence date
       |                   |
       |                   +--> extraction (local llama-server, JSON Schema)
       v
SQLite roles -> document/version grants -> effective-date window
       -> eligible passages only -> lexical + dense -> RRF -> cross-encoder
       -> evidence gate -> triage and narrative -> resolve tags to context
       -> under review or recorded abstention
       -> reviewer password + decision + signature meaning -> signed record

Business changes and their audit events share a SQLite write transaction.
```

SQLite retains original reports, model responses for successful generation, versioned SOP hashes, citations, review decisions and the append-only event chain. Application and inference communicate over IPv4 loopback. Models load from verified local directories. Every record view rechecks the viewer's current document grants, including a view of an old assessment.
