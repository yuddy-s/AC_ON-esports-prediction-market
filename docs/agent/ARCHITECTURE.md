# AC_ON Final Architecture

Status: final release architecture. The public Vercel frontend and Render API use the M4 contracts
deployed to Ethereum Sepolia on November 2, 2026. The indexer, registrar, and proposer are isolated
operator-run processes. Sepolia is authoritative; Supabase stores derived chain projections and
append-only operational records.

![Final architecture overview](../diagrams/architecture-overview.png)

The editable source for this diagram is
[`architecture-overview.excalidraw`](../diagrams/architecture-overview.excalidraw).

## Deployed Topology

| Layer | Final component | Responsibility |
|---|---|---|
| Client | Vercel React/TypeScript frontend | Fixture and market browsing, contract reads, indexed history, and wallet transaction prompts. |
| Wallet | MetaMask or another connected wallet | Signs market creation, buy, sell, challenge, resolver vote, finalize, and claim transactions. |
| API | Render FastAPI service | Serves fixtures, reviewed workflow status, indexed history, resolutions, claims, portfolios, and freshness metadata. |
| Workers | Locally operated indexer, registrar, and proposer processes | Indexes confirmed logs; submits approved fixture registrations; submits independently reviewed outcomes. Each process and signer responsibility is isolated. |
| Data | Supabase PostgreSQL | Stores derived projections plus provider observations, reviews, jobs, attempts, and audit records. |
| Provider | PandaScore plus independent organizer evidence | Supplies informational fixture/result observations. PandaScore is never independent settlement evidence. |
| Chain | Ethereum Sepolia | Hosts `PredictionMarket`, `MarketPricing`, `ACONTestToken`, and `ResolverRegistry`. This is the source of truth. |
| Randomness/admin | Chainlink VRF and a 2-of-3 Safe | Selects resolver committees; controls contract administration, roles, resolver allowlisting, and the VRF subscription. |

Public entry points:

- Frontend: <https://acon-esports-market.vercel.app>
- API: <https://ac-on-esports-prediction-market.onrender.com>
- Health: <https://ac-on-esports-prediction-market.onrender.com/health>
- Deployment handoff: [`manifest.post-setup.json`](../../deployments/sepolia-2026-11-02/manifest.post-setup.json)

## Authoritative And Derived State

Ethereum Sepolia contracts are authoritative for fixture registration, markets, quantities,
positions, deadlines, proposals, challenges, committees, votes, settlement, claims, and creator
surplus. The frontend reads balances, write eligibility, positions, and claimability directly from
the contracts.

Supabase is deliberately non-authoritative. It contains two classes of data:

1. Chain-derived projections such as market history, trades, resolution events, claims, and
   portfolio metadata. These can be rebuilt from canonical logs.
2. Operational records such as provider observations, independent reviews, registration requests,
   proposal assessments/intents, signer attempts, and audit events. Rebuilds must preserve these.

If Supabase disagrees with a contract read, the contract wins. The API exposes chain ID, contract,
ABI version, safe block, lag, and update time so clients and operators can detect stale or mismatched
projections.

## Primary Flows

### Fixture To Market

1. A server-side adapter imports a fixture observation from PandaScore or the deterministic
   manual/mock path.
2. An operator checks match identity, Team A/YES ordering, schedule, status, and an independent
   organizer source. Import alone grants no authority.
3. A user signs a registration request. The registrar worker submits only an approved request from
   its narrowly permissioned account and confirms it after receipt depth and a matching contract
   read.
4. A connected user creates and funds the market directly on Sepolia.

### Trading And Indexing

1. The frontend reads the contract quote and asks the wallet to approve ACON when needed.
2. The wallet submits guarded `buy` or `sell` transactions with a maximum cost or minimum return.
3. Sepolia emits the authoritative events.
4. The indexer waits for two confirmations, projects the events into Supabase, and advances a
   checkpoint atomically.
5. The API returns the derived history and status to the frontend. A mined transaction remains
   successful even if indexing is temporarily delayed.

### Resolution And Claims

1. A reviewed result observation permits the proposer worker to submit immutable YES, NO, or VOID.
2. An unchallenged proposal can be finalized after its challenge window. A challenge transaction
   posts a 10 ACON bond and moves the stored state to `DISPUTED`; a separate
   `requestResolverSelection` transaction starts the resolver draw.
3. Chainlink VRF selects five eligible resolver addresses. Three matching votes settle YES, NO, or
   VOID; the contract also supports one replacement round and terminal timeout paths.
4. Users claim from the contract. Winning shares pay one ACON each. A combined VOID claim pays
   `floor((YES shares + NO shares) / 2)` ACON base units. Duplicate claims revert.
5. The creator can withdraw only collateral above conservative remaining liabilities.

## Security And Trust Boundaries

- API keys, RPC credentials, database URLs, and signer keys remain server-side and outside Git.
- Registrar and proposer are separate accounts with narrow roles. There is no public arbitrary
  outcome-signing endpoint.
- Safe-owner, resolver, creator, trader, and challenger keys are not hosted by the application.
- The Safe requires two of three owners for administration; the deployer no longer has default
  administration.
- PandaScore is informational. Its URLs cannot satisfy independent evidence review, and an
  unreviewed record cannot reach either signer worker.
- Resolver eligibility and conflict checks are enforced by contracts but remain address-level;
  undisclosed control of multiple wallets cannot be detected.
- The system is testnet-only and uses test ACON. It is decentralized for trading and settlement,
  but still depends on operated data review, workers, RPC service, and hosted UI/API availability.

## Recovery Model

- Exactly one indexer processes a deployment. It resumes from its checkpoint, deduplicates by
  `(chain_id, transaction_hash, log_index)`, repairs missed ranges, and rebuilds after a reorg.
- Rebuilding deletes only chain-derived projections for the configured contract and replays
  canonical events. It preserves provider, review, assessment, job, intent, attempt, and audit data.
- Registrar/proposer uncertainty is quarantined. Operators reconcile receipt, nonce, and contract
  state before retrying.
- Provider failures retain the last observation and stop new automated proposal work.
- Key compromise requires stopping the affected worker, revoking its role through the Safe,
  granting/funding a replacement, reconciling pending state, rotating the managed secret, and then
  restarting.

Operational commands and rollback steps are in the
[`DEPLOYMENT_RUNBOOK.md`](DEPLOYMENT_RUNBOOK.md). Local development and verification are in the
[`DEVELOPER_GUIDE.md`](../DEVELOPER_GUIDE.md).
