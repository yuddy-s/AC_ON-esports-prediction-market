# AC_ON Developer Guide

Status: final release guide. AC_ON uses a public Vercel frontend and Render API, Supabase PostgreSQL,
locally operated workers, and Ethereum Sepolia. The canonical contract handoff is
[`deployments/sepolia-2026-11-02/manifest.post-setup.json`](../deployments/sepolia-2026-11-02/manifest.post-setup.json).

## Architecture And Trust Boundaries

Ethereum Sepolia contracts are authoritative for fixture registration, markets, positions,
resolution, and payouts. The React frontend combines direct contract reads with indexed history
from FastAPI. Supabase stores rebuildable projections and non-rebuildable operational/audit records.

The deployed/operated system separates four processes:

- `acon-api`: public FastAPI web service; no signer key.
- Local indexer: exactly one event indexer; no signer key.
- Local registrar: submits independently approved fixture registrations with only the registrar key.
- Local proposer: submits independently reviewed outcomes with only the proposer key.

PandaScore supplies informational observations and never determines settlement. An observation must
pass the independent [evidence review checklist](agent/EVIDENCE_REVIEW_CHECKLIST.md) before either
signer workflow can proceed.

See the [final architecture](agent/ARCHITECTURE.md) and
[deployment runbook](agent/DEPLOYMENT_RUNBOOK.md) for the complete trust and operations model.

## Repository Map

- `contracts/`: Solidity contracts, Foundry tests, deployments, and Anvil journeys.
- `backend/app/`: FastAPI, source/review workflows, indexer, gateways, and worker processes.
- `backend/migrations/`: append-only Alembic revisions through `20261102_0008`.
- `backend/scripts/`: imports, reviews, handoff validation, and public smoke tooling.
- `frontend/src/`: React UI, direct contract reads/writes, and indexed-data clients.
- `deployments/`: manifests, versioned ABIs, receipts, and sanitized evidence.
- `docs/agent/testing/`: integration results, defect records, and layer-specific evidence.

## Local Setup

### Backend

```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
alembic current
alembic upgrade head
uvicorn app.main:app --reload
```

Use SQLite for fast local unit work or a disposable PostgreSQL database for production-parity
testing. Inspect the target before any migration. Never point tests at Supabase.

Run workers from separate terminals using the same public chain configuration and database:

```powershell
python -m app.indexer.worker
python -m app.registrar_process
python -m app.proposer_process
```

Use `--once` for one controlled pass. Run exactly one indexer. Start registrar/proposer only when
their queues and signer scopes have been checked.

### Frontend

```powershell
cd frontend
npm ci
Copy-Item .env.example .env.local
npm run dev
```

Only public `VITE_*` configuration belongs in `.env.local`. Never expose RPC secrets, database URLs,
provider tokens, or private keys to the browser.

## Environment Scoping

| Process | Required private configuration | Must not receive |
|---|---|---|
| API | `DATABASE_URL` | RPC/provider credentials and every private key |
| Local indexer | `DATABASE_URL`, `SEPOLIA_RPC_URL` | Registrar/proposer keys |
| Local registrar | `DATABASE_URL`, `SEPOLIA_RPC_URL`, `REGISTRAR_PRIVATE_KEY` | Proposer, Safe-owner, or resolver keys |
| Local proposer | `DATABASE_URL`, `SEPOLIA_RPC_URL`, `PROPOSER_PRIVATE_KEY` | Registrar, Safe-owner, or resolver keys |
| Private import/review operator | `DATABASE_URL`, PandaScore token when enabled | Any browser exposure |
| Frontend | Public chain, contract, ABI, and API values only | All secrets |

All chain consumers must agree on chain `11155111`, PredictionMarket
`0x03ae48f03C7822540a91DA2168602bd49dC510E9`, deployment block `12051223`, and the
versioned ABI in the canonical manifest.

## Database And Migrations

The final migration head is `20261102_0008`.

1. Back up the database and record the current revision and table counts.
2. Confirm the connection points to the intended environment without printing credentials.
3. Run `alembic current`, review pending revisions, then run `alembic upgrade head` once.
4. Verify the final revision and compare pre/post counts. Never reset, drop, or overwrite shared data.

Chain-derived rows may be rebuilt. Provider observations, reviews, requests, assessments, intents,
attempts, and audit records must be preserved.

## Verification

```text
backend:  python -m pytest
frontend: npm test; npm run typecheck; npm run build
browser:  npm run test:e2e
contracts: forge fmt --check; forge build; forge test
public:   python -m scripts.smoke_public --api-base-url URL --frontend-url URL --manifest ../deployments/sepolia-2026-11-02/manifest.post-setup.json --max-indexer-age-seconds 120 --max-indexer-lag-blocks 20
```

GitHub Actions also uses disposable PostgreSQL 16 to verify all migrations, 78-digit `uint256`
precision, incremental indexing, duplicate delivery, missed ranges, replay, reorganization, and
rebuild preservation. Foundry CI covers unit, fuzz, invariant, six Anvil journeys, ABI/source/runtime
checks, pricing vectors, Slither, and coverage. Secret scanning runs separately.

## Deployment

The public deployment uses the Render API service only. The worker definitions in `render.yaml` are
an optional reviewed handoff, not evidence that hosted workers are active. Operate in this order:

1. Back up Supabase and apply migration `20261102_0008`.
2. Deploy the API and verify `/health` and exact Vercel CORS.
3. Start exactly one local indexer and wait for `/api/v2/indexer/status` to report the correct chain,
   contract, ABI, deployment block, recent update time, and acceptable block lag.
4. Start the local registrar and proposer only for reviewed queues, using separate local secrets and
   narrow on-chain roles.
5. Deploy/redeploy Vercel with the public Render API URL.
6. Run the read-only public smoke, then a controlled wallet lifecycle test.

Public endpoints:

- <https://acon-esports-market.vercel.app>
- <https://ac-on-esports-prediction-market.onrender.com>
- <https://ac-on-esports-prediction-market.onrender.com/health>

## Monitoring And Recovery

- `/health` proves API/database readiness. A failure returns a non-success status.
- `/api/v2/indexer/status` must be checked for both timestamp age and block lag.
- On indexer failure, ensure there is only one instance, verify chain/ABI configuration, and resume
  from the stored checkpoint. Use `--rebuild` only in a maintenance window.
- On signer uncertainty, check receipt, signer nonce, job attempt, and contract state before retrying.
- During provider failure, keep the last observation and stop new proposal work.
- Restart one service at a time and verify no duplicate log, job, intent, or transaction appears.
- Never manually advance checkpoints, reset the shared database, or downgrade it as routine recovery.

### Key Rotation

1. Disable the affected signer worker.
2. Revoke its role through the 2-of-3 Safe.
3. Generate and fund a replacement testnet-only account privately.
4. Grant only the replacement's required role.
5. Reconcile pending jobs, receipts, nonces, and contract state.
6. Replace the value in the ignored local environment without logging it and restart the single
   worker.
7. Record only public addresses and transaction hashes in sanitized evidence.

Safe-owner and resolver keys are never application-service secrets.

## Contributing And Evidence

Branch from `dev`, keep changes scoped, add regression coverage, and open a PR back to `dev`. Do not
change the frozen ABI, API semantics, or database meaning without cross-layer review.

Evidence must distinguish automated CI, local Anvil, public Sepolia, hosted services, and manual
browser tests. Store only public URLs, addresses, transaction hashes, blocks, and sanitized output.
Never store credentials, raw signatures, private provider responses, or secret-bearing logs.
