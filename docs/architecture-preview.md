# AC_ON Final Architecture Overview

This page is the presentation-friendly view of the final AC_ON system. The public frontend and API
run on Vercel and Render, the three isolated backend workers are operated locally, Supabase stores
derived and operational data, and the November 2 contracts run on Ethereum Sepolia. Sepolia is the
authoritative source of truth.

![AC_ON final architecture](diagrams/architecture-overview.png)

The editable diagram is [`architecture-overview.excalidraw`](diagrams/architecture-overview.excalidraw).
For component responsibilities, trust boundaries, lifecycle flows, and recovery behavior, see the
[final architecture document](agent/ARCHITECTURE.md).

## Authority Summary

| Data or action | Authoritative source |
|---|---|
| Fixture registration and market state | Ethereum Sepolia `PredictionMarket` |
| LMSR quantities, positions, and collateral | Ethereum Sepolia contracts |
| Proposal, challenge, resolver committee, votes, and settlement | Ethereum Sepolia contracts |
| Claimability, payouts, and creator surplus | Ethereum Sepolia contracts |
| Fixture/result observations and independent reviews | Supabase operational records and audit trail |
| Market, trade, resolution, claim, and portfolio history | Supabase projections derived from confirmed Sepolia events |
| UI status | Direct contract reads plus clearly identified API-derived metadata |

## Final Market Lifecycle

```mermaid
stateDiagram-v2
  [*] --> OPEN: create from registered fixture
  OPEN --> CLOSED: close/advance-state transaction after deadline, or evidenced early close
  CLOSED --> PROPOSED: reviewed YES / NO / VOID proposal
  CLOSED --> RESOLVER_SELECTION: no proposal after 7 days
  PROPOSED --> FINALIZED: unchallenged YES / NO
  PROPOSED --> VOID: unchallenged VOID
  PROPOSED --> DISPUTED: challenge transaction + bond
  DISPUTED --> RESOLVER_SELECTION: requestResolverSelection transaction
  RESOLVER_SELECTION --> RESOLVER_VOTING: VRF selects 5 resolvers
  RESOLVER_SELECTION --> VOID: selection deadline expires
  RESOLVER_VOTING --> FINALIZED: 3 matching YES or NO votes
  RESOLVER_VOTING --> VOID: 3 VOID votes
  RESOLVER_VOTING --> RESOLVER_SELECTION: round 1 lacks quorum
  RESOLVER_VOTING --> VOID: round 2 lacks quorum
```

`FINALIZED` and `VOID` permit claims. `CLAIMABLE` is a derived condition, not a stored market state.
Postponement is fixture metadata and never reopens or extends trading.

## Final Deployment References

- Frontend: <https://acon-esports-market.vercel.app>
- API: <https://ac-on-esports-prediction-market.onrender.com>
- Sepolia chain ID: `11155111`
- PredictionMarket: `0x03ae48f03C7822540a91DA2168602bd49dC510E9`
- ACON test token: `0xf85b2278a810410c6AE0b7490d34671E0C8e6E90`
- ResolverRegistry: `0x72deD592bCDCFd92db58D1E99A83fDa36b54f831`
- 2-of-3 Safe: `0xE33DDf0E7224245efe3D6BFcb39A78C22fbbAaac`
- Canonical handoff: [`deployments/sepolia-2026-11-02/manifest.post-setup.json`](../deployments/sepolia-2026-11-02/manifest.post-setup.json)
