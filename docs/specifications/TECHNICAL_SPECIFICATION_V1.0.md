# QUANTUM HEDGE AI — Technical Specification v1.0

Repository: `quantum-hedge-aibot` | Python 3.12 | Mode: RESEARCH_ONLY | Virtual NAV: USD 500,000

## 1. Scope and engineering contract

Build an independent multi-asset quantitative research engine for US equities, ETFs, listed futures and spot benchmarks (including FX, metals and crypto). No real orders, broker trading permissions, real-money management or execution endpoints. Virtual simulations only. Future integration with Options Quant Engine and Crypto Quant Engine via versioned read-only research contracts. Statistical arbitrage is not risk-free arbitrage. All thresholds below are provisional research parameters, not validated investment policy.

This specification consolidates the latest conversation revisions. Where earlier drafts differ, use the values here: S01 minimum price $10, holding period 20 sessions; S05 minimum edge 10 bps; margin cap 35%; OOS Sharpe 1.0 and profit factor 1.2. These choices require owner approval before later stages. Stage 00 may establish schemas but must not implement strategies.

## 2. Architecture and repository

```text
quantum-hedge-aibot/
  AGENTS.md README.md ROADMAP.md CHANGELOG.md OPEN_ISSUES.md
  pyproject.toml uv.lock Dockerfile docker-compose.yml .dockerignore
  .env.example .gitignore
  .github/workflows/ci.yml
  config/
    system.yaml universe.yaml risk.yaml providers.yaml backtesting.yaml ranking.yaml
    strategies/
      s01_equity_pairs.yaml
      s02_spy_versus.yaml
      s03_sector_neutral.yaml
      s04_futures_spreads.yaml
      s05_spot_futures_basis.yaml
  src/quantum_hedge/
    core/ configuration/ market_data/ instruments/ statistics/
    strategies/
      s01_equity_pairs/ s02_spy_versus/ s03_sector_neutral/
      s04_futures_spreads/ s05_spot_futures_basis/
    ranking/ backtesting/ risk/ portfolio/ ai_research/ api/
    notifications/ storage/ monitoring/
  dashboard/ scripts/ data/
  tests/unit/ integration/ regression/ property/ security/ fixtures/
  docs/architecture/ specifications/ decisions/ STAGE_00_ACCEPTANCE.md
```

Pipeline: provider adapters → immutable normalized data → instrument registry → statistical engine → independent strategy scanners → hard filters → ranking → virtual risk/portfolio → API/dashboard/AI reports. No AI modification of numerical results or risk settings.

Stage 00 stack: uv, Ruff, mypy strict, pytest, pytest-cov, Hypothesis, Pydantic v2, pydantic-settings, PyYAML. Later: NumPy, SciPy, pandas, Polars, statsmodels, scikit-learn, CVXPY, DuckDB, PyArrow, FastAPI, Uvicorn, Plotly. Add dependencies only when needed.

### config/system.yaml
```yaml
project:
  name: QUANTUM HEDGE AI
  version: '0.1.0'
  mode: RESEARCH_ONLY
  timezone: America/New_York
  storage_timezone: UTC
  base_currency: USD
portfolio:
  initial_virtual_nav: 500000
  real_money_enabled: false
execution:
  live_trading_enabled: false
  order_submission_enabled: false
  broker_trading_enabled: false
data:
  allow_synthetic_test_fixtures: true
  allow_synthetic_production_data: false
  require_data_provenance: true
security:
  fail_closed: true
  audit_logging: true
  allow_ai_risk_modification: false
```
Strict schemas, forbid unknown keys and coercion of invalid types; reject any attempt to enable execution. No secrets in repository. Percent-suffixed configuration values use percentage points (0.25 means 0.25%); fractions in equations use decimals.

## 3. Market data and instrument registry

Daily research first; intraday later. Candidate providers (not selected or verified): IBKR read-only market data, Databento, ThetaData, FRED, SEC EDGAR, exchange data, crypto spot feeds. No paid subscriptions in Stage 00. Provider adapters must declare capabilities, entitlements, latency and missing fields. Never silently substitute synthetic data.

Registry fields: stable instrument ID, ticker, asset class, exchange, currency, sector, timezone, session calendar, effective dates, multiplier, tick size/value, quote unit, expiry, last trade, first notice, settlement benchmark and delivery type as applicable. Futures root is not a contract ID. Maintain point-in-time membership, delisted securities, corporate actions, dividends, historical borrow rates/availability and contract metadata. Store raw and adjusted prices separately; adjusted series for research, actual prices and cash flows for simulated P&L. Record event time, availability time, ingestion time, provider, dataset version/hash. UTC internally; align by eligible sessions, never forward-fill missing executable quotes. Reject duplicates, invalid timestamps, impossible bid/ask and missing required metadata. Negative futures prices may be valid; prohibit log transforms on nonpositive values.

## 4. Common statistical engine

Use log returns for positive adjusted prices: r[t]=ln(P[t]/P[t-1]); use arithmetic changes where required for futures. Pearson/Spearman correlation on aligned returns, not price levels. Engle–Granger cointegration on I(1) price series with appropriate residual critical values; test integration order, apply Benjamini–Hochberg correction to the declared family of tested hypotheses (document preselection). OLS: y=alpha+beta*x+epsilon. Spread z-score: Z[t]=(S[t]-mean(S[t-L:t]))/std(S[t-L:t]), excluding current observation from baseline. Reject zero variance. Fit models only on information available before signal time. Half-life: regress delta S[t]=a+b*S[t-1]+error; phi=1+b; HL=-ln(2)/ln(phi) for 0<phi<1; otherwise flag unsupported monotone mean reversion. Monitor rolling beta stability, structural breaks, residual stationarity, missingness and sample size. Record model parameters and refit timestamps. Freeze hedge ratio for virtual trades unless explicit rebalancing policy is tested.

## 5. S01 — Equity Pairs Trading

Discover same-sector US equity pairs, not just seeds. Primary universe point-in-time S&P 500; future Russell 1000. NYSE/Nasdaq, USD. Minimum price $10, market cap $2bn, ADV $20m, history 756 sessions.

### config/universe.yaml (equity seeds)
```yaml
sectors:
  technology: {benchmark: XLK, seed_pairs: [[NVDA, AMD], [MSFT, ORCL], [AAPL, MSFT]]}
  financials: {benchmark: XLF, seed_pairs: [[JPM, BAC], [GS, MS], [V, MA]]}
  energy: {benchmark: XLE, seed_pairs: [[XOM, CVX], [COP, EOG], [SLB, HAL]]}
  healthcare: {benchmark: XLV, seed_pairs: [[MRK, PFE], [ABBV, AMGN], [UNH, ELV]]}
  consumer_staples: {benchmark: XLP, seed_pairs: [[KO, PEP], [PG, CL], [WMT, COST]]}
  consumer_discretionary: {benchmark: XLY, seed_pairs: [[HD, LOW], [GM, F], [NKE, LULU]]}
  industrials: {benchmark: XLI, seed_pairs: [[CAT, DE], [UPS, FDX], [UNP, CSX]]}
  communication_services: {benchmark: XLC, seed_pairs: [[T, VZ], [META, GOOGL], [NFLX, DIS]]}
  materials: {benchmark: XLB, seed_pairs: [[NEM, AEM], [NUE, STLD], [DOW, LYB]]}
  utilities: {benchmark: XLU, seed_pairs: [[NEE, DUK], [SO, D], [AEP, EXC]]}
  real_estate: {benchmark: XLRE, seed_pairs: [[PLD, FR], [O, NNN], [SPG, MAC]]}
```
Seeds require registry verification; sector classifications and ticker availability may change.

### config/strategies/s01_equity_pairs.yaml
```yaml
strategy_id: S01
mode: RESEARCH_ONLY
formation_sessions: 252
minimum_observations: 200
refit_sessions: 20
correlation_windows: [20, 60, 120, 252]
min_correlation_60d: 0.75
min_correlation_120d: 0.70
cointegration: engle_granger
max_pvalue: 0.05
max_fdr_qvalue: 0.05
hedge_method: OLS
alternative_hedge_methods: [rolling_ols, kalman_filter]
max_relative_beta_instability: 0.25
half_life_range: [2, 30]
zscore_window: 60
watch_z: 1.5
entry_z: 2.0
exit_z: 0.5
invalidation_z: 3.5
max_holding_sessions: 20
earnings_blackout_sessions: 2
require_short_availability: true
require_borrow_cost: true
```

Spread S=ln(P_A)-alpha-beta*ln(P_B). For positive beta, approximate hedge notionals N_B=beta*N_A; quantities N_A/P_A and N_B/P_B. Negative beta excluded in baseline. Canonicalize pair orientation before fitting. Z>=2 short spread; Z<=-2 long spread; abs(Z)<=0.5 exit existing virtual trade; abs(Z)>=3.5 invalidation takes precedence over entry. Structural break, earnings, stale data and costs block candidates. Scan → liquidity → correlation → cointegration/FDR → hedge → spread → half-life → event/risk → rank. Track all rejection reasons.

Acceptance: scan all available 11 sectors, auto-discover pairs, visualize spread, Z, hedge and historical virtual signals; export JSON/CSV/Parquet.

Tests (expected): S01-001 cointegrated fixture accepted; 002 correlated noncointegrated rejected; 003 Z=2.5 SHORT_SPREAD; 004 Z=-2.5 LONG_SPREAD; 005 open position Z=.3 exits; 006 Z=4 invalidation; 007 structural break blocks; 008 earnings blocks; 009 illiquid rejected; 010 unavailable borrow blocks simulation; 011 split no artificial signal; 012 deterministic rerun; 013 future mutation no historical change; 014 negative beta rejected; 015 net P&L includes costs; 016 canonical reversed pair same economic orientation; 017 zero variance rejected.

## 6. S02 — SPY Versus Relative Value (independent strategy)

Benchmark SPY total return. Universe: S&P 500 equities, 11 sector ETFs above, index ETFs QQQ/IWM/DIA/RSP, industry ETFs SMH/SOXX/KRE/XBI/XRT/XOP/ITB/IYT. Exclude SPY self-pair.

```yaml
strategy_id: S02
benchmark: SPY
beta_windows: [60, 120, 252]
primary_window: 120
min_r_squared: 0.30
max_beta_instability: 0.25
residual_accumulation_window: 20
zscore_window: 60
mean_reversion:
  require_stationary_price_spread: true
  entry_z: 2.0
  exit_z: 0.5
  invalidation_z: 3.5
  max_half_life: 30
momentum:
  lookbacks: [20, 60, 120]
  skip_recent_sessions: 5
  minimum_percentile: 0.90
conflict_policy: CONFLICTING_HYPOTHESES
```

r_i=alpha+beta*r_SPY+epsilon; expected return=alpha+beta*r_SPY; residual=actual-expected. C[t]=sum of last 20 residuals; Z computed against lagged baseline. Rolling residual sums may appear stationary mechanically; S02-A requires separately validated stationary price spread and predictive OOS evidence. S02-B momentum M=sum residuals over lookback excluding most recent 5 sessions; rank within comparable universe. Top/bottom decile strong/weak; no automatic reversion assumption. Separate model results; opposite hypotheses flagged, never silently selected. Hedge N_SPY=-beta*N_asset for signed asset exposure. Aggregate shared SPY exposure. Example asset +5%, SPY +2%, beta 1.6, alpha zero → residual +1.8%; sigma .75%, mean zero → Z=2.4.

Acceptance: daily ranking with alpha, beta, R², residual, relative strength and independent hypotheses.

Tests: S02-001 self-pair rejected; 002 synthetic beta 1.5 recovered; 003 alpha recovered; 004 residual 1.8%; 005 Z=2.4; 006 negative residual; 007 unstable beta blocks; 008 momentum percentiles; 009 conflicting hypotheses; 010 hedge rounding and residual exposure; 011 missing/stale SPY blocks; 012 aggregate SPY hedges; 013 no look-ahead; 014 rolling-sum stationarity alone insufficient; 015 falling asset outperforming expected return yields positive residual.

## 7. S03 — Sector Neutral Statistical Arbitrage

Remove market and sector effects; rank idiosyncratic deviations. Sector factor: r_sector=a+b*r_SPY+u. Asset model r_i=alpha+beta_m*r_SPY+beta_s*u+epsilon. Tradable hedge coefficients h_SPY=beta_m-beta_s*b; h_sector=beta_s. For signed asset notional N, hedge notionals=-N*h. Example asset -5%, market contribution -1.5%, sector -1.2%, alpha zero → residual -2.3%.

```yaml
strategy_id: S03
market: SPY
orthogonalize_sector: true
leave_one_out_sector_basket: true
require_point_in_time_weights: true
regression_sessions: 252
minimum_observations: 200
max_vif: 5.0
max_condition_number: 100
robust_standard_errors: true
residual_window: 20
zscore_window: 60
entry_z: 2.0
exit_z: 0.5
invalidation_z: 3.5
max_holding_sessions: 20
earnings_blackout_sessions: 2
basket:
  minimum_long_candidates: 5
  minimum_short_candidates: 5
  maximum_single_name_weight: 0.10
  maximum_market_beta: 0.05
  maximum_sector_net_exposure: 0.05
```

Exclude target from sector basket; if weights unavailable label ETF_PROXY_MODEL, do not claim leave-one-out. Require independent stationarity and predictive validation for reversion. Basket objective maximize w' mu - lambda*w' Sigma*w - C(w). Constraints: market and each sector factor exposure within tolerances, optional dollar neutrality sum(w)=0, gross and issuer caps. Start equal weight then neutralize; optimization later. Infeasible constraints return INFEASIBLE_PORTFOLIO. Factor definitions must be consistent across assets; verify exposures in tradable basis after rounding.

Acceptance: 11 sector rankings and virtual baskets with measured factor exposures.

Tests: S03-001 market removal; 002 sector removal and -2.3% residual; 003 recover synthetic coefficients; 004 collinearity rejects; 005 target weight zero; 006 long basket; 007 short basket; 008 market neutrality; 009 sector neutrality; 010 name cap; 011 insufficient candidates; 012 infeasible optimizer; 013 historical membership unchanged by future edits; 014 earnings filter; 015 missing weights labeled proxy; 016 three-leg hedge algebra; 017 nonstationary spread blocks reversion.

## 8. S04 — Futures Spread Research

Universe roots (verify exchange/contract specs): equity ES NQ RTY YM MES MNQ M2K MYM; metals GC SI HG MGC; energy CL NG RB HO MCL; agriculture ZW ZC ZS ZM ZL; ICE softs CC KC SB CT; Treasury ZT ZF ZN ZB UB; FX 6E 6B 6J 6A 6C; volatility VX; crypto BTC MBT ETH MET. CME Group, ICE US and CFE as applicable.

```yaml
strategy_id: S04
intermarket:
  pairs: [[ES,NQ],[ES,RTY],[ES,YM],[GC,SI],[GC,HG],[CL,NG],[CL,RB],[CL,HO],[ZW,ZC],[ZC,ZS],[ZW,ZS],[6E,6B],[6E,6J],[BTC,ETH]]
  formation_sessions: 252
  correlation_window: 60
  min_correlation: 0.70
  max_cointegration_pvalue: 0.05
  zscore_window: 60
  entry_z: 2.0
  exit_z: 0.5
  invalidation_z: 3.5
calendar:
  roots: [CL,NG,GC,SI,ZW,ZC,ZS,CC,KC,SB]
  contract_pairs: [[M1,M2],[M1,M3],[M2,M3],[M1,M6]]
  minimum_seasonal_years: 5
  preferred_seasonal_years: 10
treasury:
  pairs: [[ZT,ZF],[ZF,ZN],[ZT,ZN],[ZN,ZB],[ZB,UB]]
contract_policy:
  min_days_before_expiry: 10
  min_days_before_first_notice: 10
  roll_method: volume_open_interest
  allow_physical_delivery: false
  require_verified_multiplier: true
  require_verified_tick_value: true
  use_actual_contracts: true
  use_continuous_prices_for_pnl: false
```

S04-A: dollar changes X_A=M_A*delta F_A; h=Cov(X_A,X_B)/Var(X_B); signed Q_B=-round(h*Q_A). Alternatively beta-notional hedge Q_B=-round(beta*Q_A*P_A*M_A/(P_B*M_B)) for appropriate positive-price models. Do not confuse the two hedge methods. Notional=P*M*Q; P&L=sum Q*M*(F_exit-F_entry)-costs. Use micro contracts to reduce rounding risk. Check cointegration before mean-reversion hypothesis. Normalize units and currency; avoid treating unrelated commodities as interchangeable.

S04-B: calendar spread F_near-F_far; slope=(F_far-F_near)/(T_far-T_near); log slope only for positive prices. T in years. Contango when far>near; backwardation opposite. Analyze first six eligible contracts, seasonality matched by delivery month and DTE, open interest/volume migration, inventories, curvature and roll yield estimates. Actual contract ledger for P&L, explicit roll transactions and costs. Continuous series only for labeled research.

S04-C: Treasury hedge Q_B=-round(Q_A*DV01_A/DV01_B); use CTD bond DV01 adjusted by conversion factor where applicable. Missing CTD/DV01 blocks neutral hedge claim. Recalculate on CTD changes.

Acceptance: intermarket/calendar/yield curve scanners, actual contract curves, verified exposure and no artificial roll gains.

Tests: S04-001 ES +1 point=$50; 002 MES +1=$5 and NQ +1=$20; 003 signed two-leg P&L; 004 negative prices reject log only; 005 contract selection; 006 front month roll; 007 no artificial roll profit; 008 first notice blocks; 009 calendar alignment; 010 near 75 far 78 spread -3; 011 contango; 012 backwardation; 013 seasonal normalization; 014 OI migration; 015 DV01 ratio; 016 missing CTD blocks hedge; 017 rounding residual; 018 roll costs; 019 unknown multiplier blocks; 020 incompatible units rejected; 021 continuous prices forbidden for P&L.

## 9. S05 — Spot-Futures Basis Arbitrage

Universe: SPX/ES/MES, NDX/NQ/MNQ, RUT/RTY/M2K; SPY/ES and QQQ/NQ as ETF proxies; XAUUSD/GC/MGC, XAGUSD/SI; EURUSD/6E, GBPUSD/6B; BTCUSD/BTC/MBT, ETHUSD/ETH/MET; physical WTI benchmark/CL. Index levels and physical benchmarks are not directly executable spot instruments; require replicating basket or verified deliverable exposure for executable-edge status.

```yaml
strategy_id: S05
models: [equity_index_carry, commodity_carry, fx_carry, crypto_basis]
max_quote_skew_seconds: 2
max_quote_age_seconds: 5
min_days_to_expiry: 7
max_days_to_expiry: 365
require_bid_ask: true
allow_daily_indicative_basis: true
allow_etf_proxy: true
label_proxy_as_non_exact: true
min_net_edge_bps: 10
require_positive_stressed_edge: true
require_short_availability_for_reverse: true
allow_physical_delivery: false
perpetual_funding_enabled: false
```

Equity fair value F*=S*exp((r-q)*T), or (S-PV(dividends))*exp(r*T). Commodity F*=S*exp((r+u-y)*T), storage u, convenience yield y; missing y means estimated model, not executable arbitrage. FX F*=S*exp((r_quote-r_base)*T) for quote currency per base. Crypto gross basis F-S; percent=100*(F-S)/S; simple annualized percent=100*(F-S)/S*365/D. Perpetual funding deferred to Crypto Quant Engine.

Cash and carry edge=F_bid-F*(S_ask)-additional costs; reverse edge=F*(S_bid)-F_ask-additional costs with direction-specific borrowing/financing. Alternatively use raw basis minus all net carry and execution costs, never double-count. Include commissions, slippage, borrow, storage, custody, margin funding, settlement mismatch and counterparty risk as applicable. Normalize per underlying unit and USD. Capital return uses total capital committed including margin/reserve, not just spot nominal. Daily observations INDICATIVE_ONLY; intraday executable-edge candidate requires synchronized quotes, verified accessible legs and positive stressed edge. No actual execution.

Acceptance: fair value, gross/net basis, cost decomposition, data quality and capital estimate for each supported model; clearly separate indicative, estimated and executable-edge candidates.

Tests: S05-001 S=100 F=103 basis 3%; 002 90 days annualized 12.1667%; 003 zero carry fair=100; 004 r=.05 q=.02 T=1 fair=103.04545; 005 costs erase edge; 006 bid/ask used; 007 skew blocks; 008 stale blocks; 009 expiry invalid; 010 missing financing blocks; 011 unknown storage/y estimated; 012 ETF proxy flagged; 013 units conversion; 014 reverse without borrow blocked; 015 negative stressed edge rejected; 016 no double count; 017 settlement mismatch warning/block as appropriate; 018 nontradable index cannot be executable; 019 daily data indicative only.

## 10. Ranking and signal contract

Score=sum(w_i*s_i), component scores 0–100, weights sum 1. Preliminary weights (statistical quality, stability, signal strength, liquidity/costs, OOS, regime, fundamental/basis): S01 [25,20,15,15,15,5,5]; S02-A [20,20,20,15,15,5,5]; S03 [20,20,15,15,15,10,5]; S04 statistical [20,15,15,15,15,10,10]; S05 [0,15,10,25,10,0,40]. Separate momentum and seasonal profiles must be specified and approved before implementation; no fabricated missing scores. 90–100 exceptional, 80–<90 high, 70–<80 qualified, 60–<70 watch, below 60 low. Hard filters override score. Score is not probability of profit. Unvalidated OOS must be explicit; no renormalization silently hiding missing components.

```json
{
  "schema_version":"1.0", "signal_id":"S01-XOM-CVX-DEMO-001",
  "strategy_id":"S01", "mode":"RESEARCH_ONLY", "data_type":"SYNTHETIC_FIXTURE",
  "as_of_utc":"2026-01-01T21:00:00Z", "status":"RESEARCH_CANDIDATE",
  "instruments":[{"symbol":"XOM","hypothetical_side":"SHORT"},{"symbol":"CVX","hypothetical_side":"LONG"}],
  "metrics":{"correlation":0.94,"cointegration_pvalue":0.008,"hedge_ratio":0.91,"zscore":2.43,"half_life_sessions":6.2,"research_score":null},
  "risk":{"virtual_nav":500000,"maximum_risk_budget":1250,"stress_test_passed":null},
  "validation":{"data_quality_passed":true,"structural_break_detected":false,"out_of_sample_validated":false},
  "execution_allowed":false,"config_version":"0.1.0","model_version":"0.1.0","dataset_hash":"fixture_hash"
}
```
Add hypothesis, timeframe, units, provenance, rejection reasons, missing fields, model fit cutoff, quote timestamps and deterministic signal ID. Null means unavailable, not zero. Idempotent scans. API GET /api/v1/{health,universe,strategies,signals,signals/{id},pairs,spy-versus,sectors,futures/curves,basis,correlations,risk}; POST /api/v1/research/{scan,backtest}. No order API.

## 11. Independent virtual risk engine

```yaml
initial_nav: 500000
currency: USD
standard_trade_risk_pct: 0.25
maximum_trade_risk_pct: 0.50
daily_soft_stop_pct: 0.75
daily_hard_stop_pct: 1.00
weekly_loss_limit_pct: 2.00
monthly_loss_limit_pct: 4.00
correlated_group_risk_pct: 1.50
total_open_risk_pct: 3.00
maximum_drawdown_pct: 10.00
minimum_liquidity_reserve_pct: 30
maximum_gross_exposure_pct: 150
maximum_margin_utilization_pct: 35
maximum_single_issuer_exposure_pct: 10
maximum_sector_gross_exposure_pct: 30
var_confidence: 0.95
expected_shortfall_confidence: 0.975
```
Risk budget=NAV*r ($1250 at .25%, $2500 at .5%). Size=floor(budget/stressed loss per unit), constrained by liquidity, margin, exposure and integer legs; stress both legs and costs. Reject missing or zero risk estimates. Gross=sum abs(signed notionals)/NAV; net=sum signed notionals/NAV; beta=sum w_i*beta_i; volatility=sqrt(w' Sigma w); risk contribution=w_i*(Sigma*w)_i/volatility. Aggregate shared tickers across strategies, preserve strategy attribution. Historical VaR=loss quantile; ES=mean upper tail with fractional quantile mass. Drawdown=1-NAV/HWM; multipliers 100% below 3%, 75% at 3–<5%, 50% at 5–<7%, 25% at 7–<10%, zero at >=10%. Hard stop blocks new virtual exposure, allows risk-reducing exits. Define session/week/month boundaries and cash-flow-adjusted NAV; no silent resets.

Stress scenarios: SPY -10%, Nasdaq -15%, VIX spike, oil -30%, gold -15%, BTC -40%, rates +/-200 bps, correlations toward 1, hedge ratio shift 50%, spreads x5, unavailable leg, margin x2, borrow spike, provider outage. Specify coherent scenario shocks before use; these are not forecasts.

Tests RISK-001 budget $1250; 002 pair limit; 003 repeated ticker aggregation; 004 correlated cap; 005 gross/net; 006 daily hard stop; 007 drawdown stop; 008 known VaR fixture; 009 ES>=same-level VaR; 010 reserve cap; 011 stress loss exceeds budget; 012 real order impossible; 013 rounding and margin caps; 014 risk-reducing exits permitted.

## 12. Backtesting laboratory

```yaml
preferred_history_years: 10
minimum_history_years: 3
training_sessions: 504
validation_sessions: 126
test_sessions: 63
step_sessions: 63
purge_overlapping_labels: true
embargo_sessions: 20
final_holdout_sessions: 252
allow_holdout_optimization: false
fill: next_eligible_bar
cost_stress_multipliers: [1,2,3,5]
bootstrap_method: block_bootstrap
bootstrap_simulations: 10000
random_seed: 42
```
Embargo/purge must cover actual maximum label/holding horizon; extend for longer models. Require sufficient history for full split or report insufficient data. Fit only on past available data, point-in-time membership, next eligible fill after closed-bar signal. Model bid/ask, fees, slippage, dividends (including short liabilities), borrow, financing, futures roll, margin and unavailable legs. Maintain ledger, mark-to-market and cash reconciliation. No double counting corporate actions. Report sensitivity, regime results and uncertainty.

Metrics: total return, CAGR, annualized volatility, Sharpe=sqrt(252)*mean(excess daily returns)/std(excess returns), Sortino, Calmar=CAGR/max DD, profit factor=gross profits/abs(gross losses), win rate, expectancy=p_win*avg_win-(1-p_win)*avg_loss, holding period, turnover, costs, beta, tail loss, capital utilization and confidence intervals. Handle undefined denominators explicitly. Preliminary promotion: OOS Sharpe>=1, PF>=1.2, DD<=10%, positive net P&L and positive under cost x2, sufficient independent observations (initial target 100 closed virtual trades for frequent strategies; rare basis/calendar require separate approved sample criteria), regime stability and no detected leakage. Technical acceptance is separate; failed economics → RESEARCH_NOT_VALIDATED. Never tune to final holdout.

Tests BT-001 look-ahead; 002 survivorship; 003 next-bar fill; 004 commissions; 005 borrow; 006 dividends; 007 roll; 008 split isolation; 009 deterministic bootstrap; 010 future mutation invariance; 011 doubling costs cannot improve fixed-trade net P&L; 012 insufficient sample blocks promotion; 013 ledger reconciliation; 014 untouched holdout.

## 13. AI research and dashboard

AI reads validated metrics only; explains anomaly, evidence, regime, fundamental events with sources, alternative explanations, invalidation, liquidity/financing/correlation risk, OOS status and missing information. Distinguish facts, calculations, assumptions and hypotheses. Never invent prices, statistics or probabilities; never alter data, parameters, risk limits or send orders. Missing evidence → INSUFFICIENT_DATA. Dashboard: five strategy tabs, SPY ranking, sector heatmap, correlation/cointegration lab, normalized prices, spread/Z, rolling beta, half-life, curve/basis, virtual entries/exits, gross/net P&L, costs, portfolio risk, backtest lab and AI reports. Alerts (Telegram later) are research-only, deduplicated, with provenance. No real trade controls.

## 14. System acceptance

SYS-001 independent strategies; 002 common schema; 003 config versioning; 004 deterministic backtest; 005 shared exposure; 006 virtual NAV; 007 risk block; 008 restart recovery; 009 provider failure fail closed; 010 deduplication; 011 API contracts; 012 no real orders; 013 AI cannot change risk; 014 AI cannot change quotes; 015 synthetic isolation; 016 JSON/CSV/Parquet export; 017 audit trail; 018 leakage tests; 019 secret scan; 020 ledger recovery. All mandatory tests pass, zero known critical/high bugs, core coverage >=90%, lint/type checks pass, lockfile and docs present. Record actual results, not assumed passes.

## 15. Roadmap and Stage 00 authorization

00 initialization; 01 market data/registry/storage; 02 statistics; 03 S01; 04 S02; 05 S03; 06 S04; 07 S05; 08 backtesting; 09 virtual portfolio/risk; 10 ranking/API; 11 dashboard/AI/notifications; 12 independent audit. Stop after each stage for owner approval.

Stage 00 only: inspect existing GitHub repository `quantum-hedge-aibot`; verify owner/remote/default branch, request URL if unavailable. Do not create another repo or overwrite history. Create branch `stage/00-initialization`; create structure, strict config schemas, strategy registry (metadata only), docs, uv.lock, Docker and CI. No strategy implementations, paid providers or broker trading API. Local commits allowed; push branch and open PR if access available; no merge/force push. Commit message `feat(stage-00): initialize quantum hedge ai research infrastructure`.

CI: uv sync --locked, Ruff lint/format, mypy strict, pytest with coverage, config/security checks, Docker build and container smoke test. If Docker unavailable locally use CI; mark NOT_RUN/PENDING_CI until verified.

ST00-001 YAML loads; 002 unknown keys rejected; 003 invalid types rejected; 004 mandatory RESEARCH_ONLY; 005 live flag rejected; 006 order flag rejected; 007 NAV 500000; 008 five strategies registered; 009 unique IDs; 010 synthetic data test-only; 011 no secrets; 012 config versions; 013 reproducible dependencies; 014 module imports; 015 no execution interfaces; 016 CI passes; 017 Docker builds; 018 smoke test passes. Coverage >=90% of implemented core, meaningful tests only.

Report `docs/STAGE_00_ACCEPTANCE.md`: files, decisions, dependencies, exact commands/results, test counts, coverage, lint/type, Docker/CI, security, branch/commit/PR URL, limitations, open issues, acceptance status, Stage 01 plan. Summarize in chat. No next stage without approval.

## 16. AGENTS.md rules and unresolved decisions

Read this spec, AGENTS.md and ROADMAP before work. Inspect repository, plan, define tests, document decisions. Preserve validated functionality. Typed interfaces, deterministic calculations, versioned config, no hardcoded secrets, no fabricated data, no silent parameter changes, no bypass of failed tests. Run unit/integration/regression/property/security checks as applicable; update CHANGELOG and OPEN_ISSUES. Stop for approval.

Open issues: exact provider subscriptions/entitlements and historical coverage; point-in-time constituents and borrow data; precise structural-break and beta-instability estimators; score normalization and missing-score policy; S02-B and seasonal ranking weights; cost schedules, stress shock calibration, margin model, sector basket data and rare-strategy sample thresholds. Resolve before corresponding implementation; do not invent production inputs. Repository access, CI, data availability and financial performance have not been verified by the author of this specification. No code or tests have been executed as part of preparing this document.
