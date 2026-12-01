# M5 Public Deployment And Rollback Plan

Status: final deployment plan. AC_ON uses the Vercel frontend, public Render API, three isolated
local operator processes, Supabase PostgreSQL, and the November 2 Ethereum Sepolia contracts.

The full public lifecycle - reviewed fixture, market creation, buys/sell, proposal, bonded
challenge, fulfilled Chainlink VRF draw, five-member committee, votes, settlement, claims, and
surplus - is recorded in the
[November 19 evidence](../../deployments/m5-sepolia-lifecycle-2026-11-19/README.md). The
[cross-layer record](../../deployments/m5-sepolia-lifecycle-2026-11-19/cross-layer/README.md)
reconciles receipts with Supabase, the public API, and the hosted UI.

## Final Topology

```text
Browser / MetaMask
  -> Vercel React frontend
       -> Render FastAPI API -> Supabase PostgreSQL
       -> Ethereum Sepolia contracts

Local indexer (exactly one) -> Sepolia events -> Supabase projections
Local registrar             -> approved fixture jobs -> Sepolia registrar role
Local proposer              -> reviewed result intents -> Sepolia proposer role
Private provider/review flow -> Supabase observations and audit records
```

The 2-of-3 Safe owns contract administration and the VRF subscription. Safe-owner and resolver
keys are never application-service secrets. Registrar and proposer use separate least-privilege
accounts. Sepolia contracts remain authoritative.

## Configuration Ownership

| Location | Public values | Managed secrets |
|---|---|---|
| Vercel | chain, contract/token addresses, Render API URL | none |
| Render API | exact Vercel origin | database URL |
| Local indexer | chain/address/block, ABI, confirmation depth | database URL, RPC URL |
| Local registrar | public contract configuration | database URL, RPC URL, registrar key |
| Local proposer | public contract configuration | database URL, RPC URL, proposer key |
| Private operator flow | provider selection | database URL, PandaScore token and review access |
| Team custody | Safe/VRF/resolver public configuration | Safe-owner and resolver keys; never hosted |

Use only `deployments/sepolia-2026-11-02/manifest.post-setup.json` and its versioned ABI. Keep two
indexer confirmations and the verified block batch size unless a new provider configuration is
tested.

## Deployment Order

1. Review the release commit, rotate exposed credentials, and confirm secret scanning.
2. Back up Supabase; record counts and the current Alembic revision.
3. Apply migrations once and verify `20261102_0008` with preserved counts.
4. Deploy the Render API and verify `/health` plus GET-response CORS.
5. Start exactly one local indexer and verify chain/address/ABI, safe block, update age, and lag.
6. Start the local registrar/proposer only after verifying their roles, balances, and expected queues.
7. Deploy Vercel with the public API and exact Sepolia addresses.
8. Run public smoke, browser reads, and controlled MetaMask acceptance writes.
9. Store sanitized evidence and restart services individually to verify recovery.

The root `render.yaml` retains an optional hosted-worker handoff, disabled by default. It does not
describe the recorded active topology. Never start a hosted worker while the corresponding local
process is active.

## Readiness And Monitoring

- `/health` reports API/database readiness.
- `/api/v2/indexer/status` must match chain/address/block/ABI and pass both age and block-lag limits.
- Alert on unavailable health, stale index time, excessive lag, repeated RPC/provider errors,
  failed/quarantined signer jobs, or migration mismatch.
- Logs may include job IDs, transaction hashes, blocks, and stable error codes. They must not include
  credentials, raw signatures, authorization headers, or secret-bearing URLs.

## Rollback And Recovery

- **Frontend:** redeploy the last known-good Vercel commit. Chain state is unaffected.
- **API:** redeploy compatible application code; never destructively downgrade the shared database.
- **Indexer:** stop duplicate instances, retain one worker, then resume or rebuild only derived
  projections. Preserve provider, review, registration, proposal, and audit rows.
- **Signer:** disable the worker, reconcile receipt/nonce/contract state, rotate/revoke if needed,
  and retry only when the earlier transaction is proven absent.
- **Provider:** retain the last timestamped observation and stop new proposal work.
- **Contract:** suspend team-operated writes and escalate to the Safe. Immutable contract defects
  require a new reviewed deployment, manifest, ABI, roles, VRF setup, and full acceptance run.

Stopping the UI or workers does not pause direct contract calls. If a registrar closes trading early
for an incident, that closure is irreversible and must have recorded evidence; it is not a temporary
pause.

Detailed commands, recovery steps, and key rotation are in the
[deployment runbook](DEPLOYMENT_RUNBOOK.md).

## Release Checklist

- [x] Public Vercel frontend and Render API are reachable.
- [x] Public Render API and three isolated local worker processes are documented without secrets.
- [x] Supabase head is `20261102_0008` and PostgreSQL parity runs in disposable CI.
- [x] Public smoke validates health, GET CORS, chain/address/block/ABI, age, and block lag.
- [x] Full Sepolia VRF-to-settlement lifecycle and cross-layer reconciliation are recorded.
- [x] Evidence review prevents unreviewed/provider-only records from reaching signer submission.
- [x] Rollback and key-rotation procedures are documented.
- [ ] Recheck health, worker freshness, secrets, and the chosen demo market immediately before the
      final live demonstration.
