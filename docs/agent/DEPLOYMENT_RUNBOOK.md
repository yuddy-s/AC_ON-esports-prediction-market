# AC_ON Deployment And Recovery Runbook

Status: final release runbook. Vercel and the Render API are public; the indexer, registrar, and
proposer are isolated local operator processes connected to Supabase and Ethereum Sepolia.
Historical M3 addresses and procedures are intentionally excluded.

## Canonical Release

- Frontend: <https://acon-esports-market.vercel.app>
- API: <https://ac-on-esports-prediction-market.onrender.com>
- Health: <https://ac-on-esports-prediction-market.onrender.com/health>
- Network: Ethereum Sepolia, chain ID `11155111`
- PredictionMarket: `0x03ae48f03C7822540a91DA2168602bd49dC510E9`
- Deployment block: `12051223`
- ACON: `0xf85b2278a810410c6AE0b7490d34671E0C8e6E90`
- ResolverRegistry: `0x72deD592bCDCFd92db58D1E99A83fDa36b54f831`
- 2-of-3 Safe: `0xE33DDf0E7224245efe3D6BFcb39A78C22fbbAaac`
- Migration head: `20261102_0008`
- Manifest: [`manifest.post-setup.json`](../../deployments/sepolia-2026-11-02/manifest.post-setup.json)

Never mix an address, deployment block, or ABI from another release.

## Service Layout

The recorded deployment uses one Render service plus three local processes from the same reviewed
commit:

| Process | Command | Instances | Sensitive scope |
|---|---|---:|---|
| `acon-api` | `cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT` | 1+ web | Database only |
| Local indexer | `cd backend && python -m app.indexer.worker` | exactly 1 | Database and RPC |
| Local registrar | `cd backend && python -m app.registrar_process` | at most 1 | Database, RPC, registrar key |
| Local proposer | `cd backend && python -m app.proposer_process` | at most 1 | Database, RPC, proposer key |

The worker entries in [`render.yaml`](../../render.yaml) are an optional future handoff and are
disabled by default. They are not part of the recorded deployment. Do not start a hosted worker
while its local counterpart is active; the indexer must never have two checkpoint writers.

## Pre-Deployment Checklist

1. Review the target commit and confirm CI is green.
2. Back up Supabase and record the current Alembic revision and table counts.
3. Confirm the public manifest and versioned ABI exist in that commit.
4. Confirm the registrar/proposer public addresses retain only their intended roles and have enough
   Sepolia ETH.
5. Confirm the Safe owns contract administration and the VRF subscription, and the market remains a
   registered consumer.
6. Confirm the API has only its database/CORS configuration and worker secrets exist only in the
   ignored local environment. Do not host Safe-owner, resolver, creator, trader, or challenger keys.
7. Keep the PandaScore token in the private import/review environment unless that service actually
   performs the import. It never belongs in the frontend.

## Database Release

From a controlled backend environment:

```powershell
alembic current
alembic upgrade head
alembic current
```

Expected final revision: `20261102_0008`. Compare pre/post row counts and preserve all existing
records. If a migration is destructive or ambiguous, stop; do not reset, drop, truncate, or force a
downgrade.

## Deployment Order

1. Deploy `acon-api`. Set `DATABASE_URL` and the exact Vercel `FRONTEND_ORIGIN`.
2. Check `/health` and verify the actual GET response includes the allowed CORS origin.
3. On the operator machine, check that no other indexer uses the shared database. Start exactly one
   local indexer with the canonical public values, `DATABASE_URL`, and `SEPOLIA_RPC_URL`:

   ```powershell
   cd backend
   python -m app.indexer.worker
   ```
4. Wait for `/api/v2/indexer/status` to match chain, contract, deployment block, ABI, confirmation
   depth, recent update time, and configured maximum block lag.
5. Inspect the expected queues, then start registrar and proposer in separate local terminals only
   when processing is intended:

   ```powershell
   cd backend
   python -m app.registrar_process
   python -m app.proposer_process
   ```

   Use `--once` for one controlled pass. Each process reads only its own role key from the ignored
   local environment.
6. Deploy/redeploy Vercel with `VITE_API_URL` set to the Render API and the canonical public contract
   addresses.
7. Run the public smoke command and inspect the sanitized output before storing it.

```powershell
cd backend
python -m scripts.smoke_public `
  --api-base-url https://ac-on-esports-prediction-market.onrender.com `
  --frontend-url https://acon-esports-market.vercel.app `
  --manifest ../deployments/sepolia-2026-11-02/manifest.post-setup.json `
  --max-indexer-age-seconds 120 `
  --max-indexer-lag-blocks 20
```

The smoke must fail for an unhealthy API, incorrect CORS on the GET response, chain/address/ABI
mismatch, stale timestamp, or excessive block lag.

## Operational Checks

### Indexer

- Confirm one instance only.
- Confirm the safe block advances and stays within the accepted lag.
- Compare at least one projected event with its Sepolia receipt and log index.
- A restart must resume from the checkpoint without duplicate `(chain_id, transaction_hash,
  log_index)` rows.

### Registrar And Proposer

- Inspect the expected queue before enabling either signer.
- Confirm receipt success, required confirmations, and a matching contract read before marking a job
  confirmed.
- Treat an unknown submission as quarantined. Reconcile attempt, receipt, nonce, and contract state
  before any resend.
- Never expose a public endpoint that chooses an arbitrary proposal outcome.

### Provider And Evidence

- PandaScore imports are observations, not approvals or chain transactions.
- Review the exact observation against an independent organizer source using the
  [evidence checklist](EVIDENCE_REVIEW_CHECKLIST.md).
- Corrections require a new observation and review.
- On provider failure or rate limiting, preserve the previous observation and stop new proposal
  work rather than guessing.

## Recovery

### API Or Database Failure

1. Stop the local registrar and proposer if database health is uncertain.
2. Verify Supabase availability and `/health` without printing the connection string.
3. Restore configuration or application code from the last reviewed release.
4. Restart the Render API, then local processes one at a time, checking counts and queues after each.

### Indexer Failure Or Reorganization

1. Stop duplicate local instances and retain exactly one indexer.
2. Verify RPC chain ID, contract, deployment block, ABI, and checkpoint hash.
3. Resume normally for transient failures or missed ranges.
4. Use `python -m app.indexer.worker --rebuild` only in a maintenance window when canonical repair
   requires it.
5. Verify operational records survived and compare projections with chain receipts.

### Signer Uncertainty

Stop the affected signer. Inspect its append-only attempt record, transaction receipt, account nonce,
and current contract state. Retry only when evidence proves the earlier transaction was never
submitted. Never delete the uncertain attempt to make a queue appear clean.

### Key Compromise

1. Stop the affected local signer process.
2. Revoke the role through the Safe.
3. Grant/fund a new testnet account with only the required role.
4. Reconcile pending work and rotate the value in the ignored local environment.
5. Restart and record public addresses/transactions only.

## Rollback

- Roll application services back to the previous reviewed commit; do not automatically downgrade
  the shared database.
- If the API release is bad, keep local signer processes stopped until API/database compatibility is known.
- If a worker release is bad, stop only that local process and leave the API/other roles isolated.
- Contract redeployment is a last resort for a confirmed contract-level blocker and requires a new
  manifest, ABI, deployment block, frontend configuration, indexer registration, and Safe/role/VRF
  setup. Existing contracts and evidence remain immutable.

## Evidence And Limitations

Record UTC time, environment, public actor address, fixture/market, transaction hash/block, contract
result, database/API result, UI result, and pass/fail status. Never store secrets or raw signatures.

AC_ON is testnet-only. Hosted services and RPC/provider availability can affect discovery and
derived history, but cannot change authoritative balances or settlement. Resolver conflict checks
operate at the address level, and independent organizer evidence remains a human operational step.
