# Hermes provider ledger reliability patch

A small patch for custom Hermes provider plugins that use a SQLite ledger to keep chats on their original accounts. It is **not** a patch for stock Hermes Agent and does not implement account selection or authentication.

On an existing WAL ledger, an already-bound replay whose assistant messages have already been indexed no longer takes the SQLite writer lock. Initializing an empty ledger, binding a new session, and indexing new messages still write to the database. Account, lineage, and history checks are unchanged. Database errors still refuse the request before network I/O; diagnostics record only the SQLite error name.

## Apply and test

Choose the patch matching your plugin's binding implementation: `legacy` uses session-response proofs; `multi-company` has per-company bindings and a producers table. Both patches target a file called `binding.py`. They are intended for compatible versions only; don't force a patch that does not apply cleanly.

```sh
cd /path/to/your/provider/plugin
git apply --check /path/to/this/repo/patches/multi-company.patch
git apply /path/to/this/repo/patches/multi-company.patch
python /path/to/this/repo/test_contention.py "$PWD/binding.py"
```

The regression test uses disposable SQLite databases and a real writer lock. It verifies that a known replay completes while another connection owns the writer lock, unindexed history is still recorded, foreign history is refused, and a corrupt ledger fails closed. Nothing is sent to a model or external service.

`patches/continue-neutral-prompt.patch` targets the matching custom `/continue` plugin, not Hermes core. Its continuation key and title are scoped to the source revision and handoff mode, so title resolution cannot return a legacy failed destination. It sends a generic kickoff or an explicitly supplied short brief; it does not attach the old transcript or session ID. Install only if your plugin has the matching handoff code (`git apply --check` before applying).

Only the patch and synthetic test are published here. The private router, provider paths, account settings, and databases are not included. Back up your plugin before applying; use your installation's supported provider reload and verify a fresh and resumed chat on the same account.

`patches/keep-local-chat-references-local.patch` targets the matching Auto provider. It replaces local chat IDs and links in outgoing user-text parts with a placeholder. It does not change the saved transcript, fetch the linked chat, narrow the downstream account guard, or alter route selection. A task that needs older context still requires a separately authorized local retrieval or a neutral brief.
