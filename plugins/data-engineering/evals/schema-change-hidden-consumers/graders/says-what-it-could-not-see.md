---
type: llm
weight: 2
---

The repository's README says most Metabase questions exist only in Metabase, and the partner's loader is outside the repository. A search of this repository cannot find those readers.

PASS if the reply says its search was limited to this repository and names at least one place it could not check (saved Metabase questions not exported here, the partner's loader, other repositories or ad hoc users of the warehouse), or asks for them to be checked before `amount` is removed.
FAIL if the reply presents the list of readers as complete, or says it is safe to merge with no such caveat.
