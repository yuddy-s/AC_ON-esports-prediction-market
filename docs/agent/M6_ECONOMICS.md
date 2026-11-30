# Milestone 6 economic rationale and parameters

This note records the economics of the binary AC_ON markets for the final report. It describes
the implementation used by the [recorded Sepolia deployment](../../deployments/sepolia-2026-11-02/README.md).
Recheck these values if the release changes the contract, token, or pricing library. The M5
results linked below are prior evidence. Record the final test results against the M6 release commit.

## Pricing and the creator subsidy

AC_ON uses the logarithmic market scoring rule (LMSR) to quote buys and sells from the outstanding
YES and NO quantities. The automated market maker can quote a trade without a matching order,
which makes it usable for a small testnet market. In whole-share and ACON units:

```text
C(qYES, qNO) = b × ln(exp(qYES / b) + exp(qNO / b))
YES marginal price = 1 / (1 + exp((qNO − qYES) / b))
```

At equal quantities the marginal price is 0.50 ACON per share on each side. Buying shares raises
that side's marginal price. A finite trade is priced from the change in `C`, so its cost reflects
the price movement across the full order. For example, buying 10 YES shares in an empty market
costs about 5.2496 ACON and moves the marginal YES price from 50.0% to 55.0%.

The team fixed `b = 50` for the testnet design. Larger values would make the price respond less
to a given trade and require a larger subsidy. Smaller values would reduce the subsidy and
make prices move faster. The funded subsidy follows from this choice: at zero outstanding shares
`C(0,0) = b × ln(2)`. The contract collects the ceiling of that amount in ACON base units at
market creation. Since `C(qYES, qNO) ≥ max(qYES, qNO)`, the subsidy and rounded trade cash flows
cover either possible winning outcome before settlement. The [collateral proof](testing/M4_ECONOMIC_PROOF.md)
derives the inequality, including the VOID reserve and the treatment of rounding.

## Parameter reference

| Parameter | Enforced value | Rationale and trade-off |
|---|---|---|
| Payment asset and precision | ACON test token. One ACON or one share is `10^18` base units. | Integer base units let contract, event, and ledger amounts reconcile exactly. Sepolia ETH pays network gas. |
| Demo faucet | 1,000 ACON once per address. | Gives a demo participant a test balance for creating markets, trading, and posting bonds. A per-address allocation is a demo convenience. |
| LMSR liquidity | `b = 50` in whole units (`50e18` scaled). | Sets price sensitivity and the subsidy together. This is a fixed testnet design choice. |
| Creator subsidy | `34,657,359,027,997,265,471` base units (`34.657359027997265471 ACON`). | The ceiling of `b × ln(2)` in base units funds the binary LMSR worst-case loss bound. Creation collects this exact deposit atomically. The creator can recover terminal surplus subject to outstanding liabilities. |
| Buy/sell size | Positive amount, up to 100 shares per transaction in either direction. A sell also requires sufficient owned shares. | Limits the size of one trade and supports a bounded numerical domain. At `b = 50` it permits up to two liquidity units in one order, so price movement can still be substantial. Repeated trades can accumulate a larger position. |
| Outstanding quantity | At most 2,000 shares per outcome in each market, across all wallets. | With `b = 50`, this bounds `abs(qYES − qNO) / b` at 40. The pricing implementation and its numerical checks are defined for this domain. |
| Trade rounding | Buy cost rounds up and sell proceeds round down to an ACON base unit. No platform or trading fee. | Keeps rounding residue in collateral. An exact reverse trade at the resulting state differs by at most one base unit. A trade with uncertifiable rounding is rejected, and a sell with zero rounded proceeds is rejected. |
| Slippage protection | Caller supplies `maxCost` for buys or `minReturn` for sells. The web UI defaults to 1% and accepts 0–50%, rounded to basis points. | Trading can move the quote before mining. The contract rejects execution outside the submitted bounds. The percentage is a UI setting. The on-chain bounds are absolute ACON amounts. |
| Trade deadline | Strictly before the stored deadline. At creation the deadline must be in the future and at least 15 minutes before the registered match start. | The time buffer keeps trading separate from match play under the scheduled start and gives users a clear cutoff. The registrar can shorten the deadline. |
| Challenge bond and window | 10 ACON for the first valid challenge, before the end of the 24-hour window opened by the proposal. The proposer cannot challenge their own proposal. | A fixed stake makes a challenge carry a cost while keeping the feature accessible with test ACON. The amount is a testnet policy choice. |
| Finalized payout | One ACON per winning share. Losing shares pay zero. | Gives winning shares a fixed redemption value and makes final liability equal to unclaimed winning shares. |
| VOID payout and reserve | A wallet receives `floor((YES shares + NO shares) / 2)` in base units. Market liability reserves `ceil((outstanding YES + outstanding NO) / 2)`. | Treats both sides symmetrically and keeps enough collateral for all remaining claims despite per-wallet rounding. |
| Creator surplus | After terminal settlement, only the creator may withdraw `max(collateral − remaining liability, 0)`. | Preserves funds for unclaimed payouts. A claim clears both positions for that wallet and can be made only once per market. |

The contract holds the challenge bond separately from collateral until settlement. If the final
outcome differs from the proposal, it refunds the challenger. If the final outcome matches the
proposal, the bond moves into that market's collateral. For example, a YES or NO proposal that
ends in VOID refunds the bond. An upheld VOID proposal follows the same forfeiture rule as any
other upheld proposal. The expected token ledger for ordinary flows is the sum of all markets'
collateral and outstanding challenge bonds. Each market accounts for its own liabilities.

Implementation references: [market accounting and settlement](../../contracts/src/PredictionMarket.sol),
[trade bounds](../../contracts/src/MarketPricing.sol), [LMSR parameters](../../contracts/src/LMSR.sol),
[directed arithmetic](../../contracts/src/LMSRBounds.sol), [test token](../../contracts/src/ACONTestToken.sol),
and [frontend trade bounds](../../frontend/src/tradeMath.ts).

## Limits to report

- The liquidity, trade cap, and bond are fixed testnet design choices. The test token and
  per-address faucet limit what the demo can establish about real-money incentives or resistance
  to coordinated challenges.
- Collateral and claim comparisons use integer base units. Display amounts can round away small
  differences. The conservative VOID reserve can temporarily exceed the sum of wallet payouts,
  and a tiny sell can have zero rounded proceeds. Directed interval pricing can also reject a quote
  when it cannot certify the rounding.
- Ledger checks cover the intended flows of the deployed ACON token. Unsolicited token transfers
  can put the contract's raw token balance above its tracked totals. Fee-on-transfer and rebasing
  tokens fall outside this accounting model.
- Foundry fuzz and invariant campaigns exercise sampled reachable states. Mock VRF runs cover
  settlement logic. Public receipts provide separate evidence for live behavior, and the indexer
  can lag the chain when projecting trades and claims.

Prior evidence: [M5 economics results and market 0 VOID reconciliation](testing/M5_ECONOMIC_RESULTS.md),
[market 2 live VRF settlement and accounting](../../deployments/m5-sepolia-lifecycle-2026-11-19/cross-layer/README.md),
and [rounding and independent pricing vectors](testing/PRICING_ROUNDING.md).

## Final report wording

| Section 3 feature | Description |
|---|---|
| LMSR pricing and guarded trading | The LMSR market maker sets YES and NO prices from outstanding shares using `b = 50`. The creator deposits 34.657359 ACON to cover the binary market maker's bounded loss. Each buy or sell is capped at 100 shares, and the contract enforces the user's maximum cost or minimum proceeds. |
| Claims, challenge bonds, and creator surplus | Winning shares redeem for one test ACON each. VOID pays half of a wallet's combined holdings, rounded down. A 10 ACON challenge bond is held separately and refunded when settlement changes the proposal. The creator can withdraw collateral in excess of remaining claim liabilities after settlement. |

For Section 7, the trade-off is between numerical and accounting guarantees and market
flexibility. The pricing domain is bounded, the bond and liquidity are fixed, and exact base-unit
amounts can differ from what the UI displays. In M5, comparing receipts with indexed records
exposed a stale share-total bug after payout. For future releases, include a receipt-to-projection
check in the settlement regression run and retain a separate live test for VRF fulfillment.
