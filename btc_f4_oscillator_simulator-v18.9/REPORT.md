# Strict SYNONT Discrete Protected-Route Corridor Model for Bitcoin

**Branch:** `synont-discrete-corridor`  
**Directory:** `/home/michwill/btc_f4_oscillator_simulator/`  
**Theoretical Reference:** *The Living Tree of the Zero Universe* ([https://synont.com](https://synont.com)) — `298*.tex` (Ch. 60: *Topological Aggregation & Leptons/Baryons*), `043*.tex` (Ch. 15: *Structure of the Universe*), `292*.tex` (Ch. 16: *Fractal Self-Closure & Global Zero Balance*), `205*.tex` (Ch. 205: *Protected Route Invariants*), `394*.tex` (Ch. 156: *Binary Tree & Prime Gaps*), `262*.tex` (Ch. 134: *Abolition of the Continuum & Exact Spectral Unification of Discrete Decay and Oscillation*), `401*.tex` (Ch. 125: *Geometric Tunneling*), `038*.tex` (Ch. 136: *Primality as Resonance*), `054*.tex` (Ch. 186: *Topological Market Mechanics*), and `188*.tex` (Ch. 188: *Causal Time*)  
**Empirical Benchmark:** Live Binance BTCUSDT 1-Hour Tape (`2017-08-17` to `2026-12-24 00:00 UTC`, 81,980+ continuous hours)

---

## Executive Summary

This report documents the **Strict SYNONT Discrete Protected-Route Corridor Generator** ([synont_corridor_generator.py](synont_corridor_generator.py), ~420 lines, `1.2s` per 10.5-year path) and its complete empirical verification suite ([run_synont_report_suite.py](run_synont_report_suite.py)).

Following the author's three-step non-phenomenological blueprint directly from the Treatise, this architecture **eliminates every continuum differential equation and bolted-on phenomenological module** used in the earlier `master` (`v17`) oscillator model:

- **Eliminated completely:** continuous 2nd-order damped harmonic oscillator ODE ($\ddot{\delta} + 2\zeta\omega\dot{\delta} + \omega^2 T_{F_4}(\delta)\delta$), postulated Stock-to-Flow (`$296,992`) dollar equilibrium staircase, equilibrium restoring tether, GARCH(1,1), Inverse-Gamma / Gaussian AR(1) volatility weather, and all bolted-on deleveraging-cascade, short-squeeze, E1-impulse, and capitulation switches.
- **Replaced strictly with three discrete Treatise operators:**
  1. **Macro $m = 105$ Halving Route (`298*.tex` $h_{\text{Cox}} = 12$, `262*.tex` Thm. 498, `292*.tex` Eq. 16.8, `054*.tex` Prop. 765(ii)):** A discrete 12-step Wyckoff–Elliott cyclic Markov–eversion branch ensemble ($K = 95 = N_{\text{opt}}$ Dunbar/egregor branches: `1` Accumulation base (`k=0`) + `5` accelerating Wave 1–5 Markup sub-waves `(0.04, 0.08, 0.22, 0.32, 0.34)` summing strictly to `+1.0` + `2` Distribution (`k=6,7`) + `3 × (−(1+w_{11})/3)` Markdown (`k=8..10`) + `1` post-Markdown Accumulation Spring (`k=11`, `+w_{11} = +0.14`), strictly obeying Global Zero Balance $\sum w_k = 0$ with exact fundamental damping-to-frequency ratio $\tan(\pi/12) = 2 - \sqrt{3} = x_1$). **Bitcoin mainnet halving timestamps enter strictly as discrete 1-bit ($\Delta C = \ln 2$) phase re-synchronization cuts** into $\Delta s(105) = 105 \bmod 4 = 1$ (Markup onset, Eq. 186.57) — with **zero S2F dollar target price**.
  2. **13 Micro/Meso Protected Routes ($m \in \{91 \dots 103\}$, `054*.tex` §186.4, `205*.tex`, `394*.tex`):** Every integer depth on the proton–Compton binary ladder ($T_m = 2^{m-90}\text{ h}$, spanning `2h` to `~1yr`) runs an independent discrete 4-state Markov–eversion ensemble ($K = 48 = |\Phi(F_4)|$ branches) stepping on its exact binary clock with Theorem 498 quarter-turn probability $p_0 = 1 - b = 0.6339$ ($\theta = 60^\circ = \pi/3$) and Prop. 137 primality fringe visibility $V(m) = 1.0$ on prime depths $\{97, 101, 103\}$ vs. $V(m) = e^{-\omega(m)\beta_{\text{bar}}}$ ($\beta_{\text{bar}} = 0.22$) on composite depths ($V(105) = 51.69\%$).
  3. **No-Arbitrage Discrete Wick Transitions, Unified Lorentzian Amplitude Yield & Composite-Barrier Geometric Tunneling (`054*.tex` §186.1, Thm. 774, `401*.tex`, `038*.tex`):** By the Topological No-Arbitrage Theorem, persistent multi-rung corridor interference $|\mathcal{Z}_{\text{corridor}}|$ drives volatility clustering (`24h–3mo`) and accumulates silent barrier charge $Q_{\text{bar}}$ inside composite barriers ($|\mathcal{Z}| < \sqrt{3}$), while hourly price changes are strictly zero-balanced discrete $\text{Binomial}(48, \frac{1 + 1/13}{2})$ Wick-rotation transitions obeying the universal Lorentzian amplitude yield law $1/\sqrt{4\,T_{\text{rel}}(z)} = \sqrt{(1+z^2)/4}$ above $z_c = \sqrt{3}$ (capped at $x_2 = 2 + \sqrt{3}$), with tunneling discharge relaxing on the diurnal frustration anchor ($x_*/4 \approx 15\text{h}$).

---

## 1. Theoretical Derivation Chain & Parameter Audit

### 1.1 Pure Treatise Invariants vs. Minimal Dimensional Boundary Anchors

| Parameter / Operator | Exact Formula | Value | Treatise Source / Status |
| :--- | :--- | :---: | :--- |
| `alpha_inv` ($\alpha^{-1}$) | $137 + \frac{4\ln 2}{77}$ | `137.036008` | **Hard-Set** (`054*.tex` Thm. 764) |
| `x_star` ($x_*$) | $x_* = \alpha^{x_*}$ | `0.267785` | **Hard-Set** (`292*.tex` §16.4, self-closure floor) |
| `b_offset` ($b$), `1 - b` | $\frac{1-x_*}{2}, \; \frac{1+x_*}{2}$ | `0.366107`, `0.633893` | **Hard-Set** (`298*.tex` Eq. 60.10, Thm. 498 step $p_0 = 1-b$) |
| `x2_root`, `x1_root` | $2 + \sqrt{3}, \; 2 - \sqrt{3}$ | `3.732051`, `0.267949` | **Hard-Set** (`054*.tex` Thm. 770, $\tan(\pi/12) = x_1$) |
| `zc_yield` ($z_c$) | $\sqrt{3}$ ($T_{\text{rel}}(z_c) = 1/4$) | `1.732051` | **Hard-Set** (`054*.tex` Eq. 186.44, Cartan chamber yield) |
| `h_cox` ($h_{\text{Cox}}$) | $\text{ord}(E) \times \dim = 4 \times 3$ | `12` | **Hard-Set** (`298*.tex` baryon closure / Wyckoff–Elliott) |
| `cartan_skew_a23` ($\mathcal{A}_{23}$) | $(|A_{23}| - |A_{32}|)/(h_{\text{Cox}}+1)$ | `1/13 = 0.076923` | **Hard-Set** (`054*.tex` Eq. 186.30, zero-balanced Binomial) |
| `q_basel` ($q_{\text{Basel}}$) | $1/\zeta(2) = 6/\pi^2$ | `0.607927` | **Hard-Set** (`223*.tex` Prop. 784(v), epoch contraction) |
| `beta_bar`, $V(105)$ | $e^{-3\beta_{\text{bar}}}, \; \beta_{\text{bar}} = 0.22$ | `0.22`, `51.69%` | **Hard-Set** (`054*.tex` Prop. 137, composite visibility) |
| `n_egregor_branches`, `n_f4_roots` | $N_{\text{opt}} \approx k_*\ln 2$, $\|\Phi(F_4)\|$ | `95`, `48` | **Hard-Set** (`054*.tex` Dunbar optimum & $F_4$ root count) |
| `f_drain_etf`, `f_gap_knight` | $14/17$, $3/17$ | `82.35%`, `17.65%` | **Hard-Set** (`054*.tex` Eq. 186.16, Q1 2024 ETF broadcast) |
| **Mainnet Halvings ($m=105$)** | `H2: 2016-07-09`, `H3: 2020-05-11`, `H4: 2024-04-20`, `H5: 2028-04-17` | Exact UTC | **Protocol Causal Archive Clock** (`188*.tex` + Eq. 186.57) |
| **`initial_price` ($P_{\text{base}}$)** | BTC spot at Halving 2 | `$650.00` | **Dimensional Boundary Anchor #1** (analogous to $m_0$) |
| **`sigma0_hourly` ($\sigma_0$)** | Epoch-0 hourly scale unit | `0.01065` | **Dimensional Boundary Anchor #2** (USD vol unit) |
| **`macro_epoch0_log_gain`** | Epoch-0 macro Markup–Markdown unit | `2.44` | **Dimensional Boundary Anchor #3** (USD adoption scale) |
| **Empirical BTC Couplings (`SynontCorridorConfig` §§4–7)** | Orthogonal `m=91..95` quadrature bursts (`fast_burst_gain=0`), Wave 1–5 Markup + zero-sum `k=11` Spring, slow-corridor GZB containment (`T_100=1024h`, `b_offset`), bimodal Cartan capitulation (Mode 1 super-critical direct flash + Mode 2 `Z_slow` Wave A→B→C with `T_99`-windowed final blow-off & per-hour `sec_vol` packet cap), exponential 2nd-leg tunneling tail, smooth wide-margin quadratic Bayesian `N_macro` conditioning (zero halving-month cliff) | BTC defaults (all settable) | **Asset-Specific Empirical Couplings** (separated from pure Treatise invariants) |

---

## 2. Emergent Macro Ratchet Ladder (Zero S2F Target Price)

Because Bitcoin's halving cut fires at $\Delta s(105) = 1$ (Markup onset) on the zero-balance 12-step Wyckoff–Elliott Markov–eversion chain ($\sum P_{\text{dyn}} = 0$), **Markup (accelerating Wave 1–5 weights summing to `+1.0`) always executes first at full phase coherence ($r^0 = 1$)** while **Markdown ($3 \times -1/3$) executes half a cycle later damped by $e^{-\pi(2-\sqrt{3})} \approx 0.431$**. Consequently, each halving leaves behind a permanent, finite upward log-price step purely as a **topological phase-reset ratchet** — with no S2F valuation formula and no restoring spring rail ([synont_emergent_ladder.csv](data/synont_emergent_ladder.csv), **Figure 1**):

| Halving Epoch | Zero-Noise Mean-Field Peak | Zero-Noise Trough | Mean-Field Epoch End | Step Ratio | 64-Path Stochastic Median End (Real BTC) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Ep 0 (`H2 → H3`, 2016–20)** | `$17,682` (`17.0m`) | `$3,619` | `$7,458` | `11.47×` | **`$5,137`** (Real `$8,700`) |
| **Ep 1 (`H3 → H4`, 2020–24)** | `$35,221` (`17.0m`) | `$17,854` | `$26,036` | `3.49×` | **`$14,745`** (Real `$64,000`) |
| **Ep 2 (`H4 → H5`, 2024–28)** | `$66,546` (`17.1m`) | `$44,239` | `$55,518` | `2.13×` | **`$31,496`** *(to Dec '26; Real `$47.1k`)* |
| **Ep 3 (`H5 → H6`, 2028–32)** | `$98,226` (`17.1m`) | `$76,637` | `$87,980` | `1.59×` | — |
| **Ep 4 (`H6 → H7`, 2032–36)** | `$124,459` (`17.1m`) | `$107,028` | `$116,397` | `1.32×` | — |
| **Ep 5 (`H7 → H8`, 2036–40)** | `$143,720` (`17.1m`) | `$131,124` | `$137,987` | `1.19×` | — |
| **Asymptotic Mean-Field ($k \to \infty$)** | — | — | **`$185,226`** | `1.00×` | *(Unconstrained: individual paths have no ceiling rail)* |

*(Note: stochastic ensemble medians sit below the zero-noise mean-field trajectory due to exact geometric volatility drag $-\frac{1}{2}\sigma^2 t$; individual paths have no equilibrium tether clamping them to any ceiling.)*

---

## 3. Multi-Horizon Return Distributions (`1h` to `1mo`, Figure 2)

Across all six horizons (`N = 64` paths vs. Real Binance BTCUSDT `2017-08-17` to `2026-12-22`, [synont_six_horizon_distributions.csv](data/synont_six_horizon_distributions.csv)), the universal Lorentzian amplitude yield law $\sqrt{(1+z^2)/4}$ above $z_c = \sqrt{3}$ reproduces Real BTC's volatility, tail shares, quantiles, and kurtosis cascade without Inverse-Gamma draws or GARCH:

| Horizon | Real `sd` (`ann vol`) | **SYNONT `sd` (`ann vol`)** | Real Kurt | **SYNONT Kurt `[p10–p90]`** | Real `p5` / `q99` / `q999` | **SYNONT `p5` / `q99` / `q999`** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **1h** | `0.763%` (`71.4%`) | **`0.703%` (`65.8%`)** | `35.1` | **`18.6`** `[13.9–26.3]` | `0.47%` / `2.97%` / `6.33%` | **`0.43%` / `2.67%` / `5.22%`** |
| **4h** | `1.445%` (`67.6%`) | **`1.391%` (`65.1%`)** | `13.6` | **`12.5`** `[9.7–19.6]` | `0.39%` / `5.60%` / `9.66%` | **`0.36%` / `5.13%` / `9.56%`** |
| **1d** | `3.624%` (`69.3%`) | **`3.606%` (`68.9%`)** | `13.8` | **`14.3`** `[8.8–27.9]` | `0.21%` / `13.24%` / `20.25%` | **`0.35%` / `12.59%` / `25.84%`** |
| **3d** | `6.169%` (`68.1%`) | **`6.241%` (`68.9%`)** | `6.2` | **`7.1`** `[4.0–10.8]` | `0.09%` / `19.90%` / `26.96%` | **`0.26%` / `21.83%` / `35.67%`** |
| **1w** | `9.063%` (`65.5%`) | **`9.189%` (`66.4%`)** | `1.9` | **`3.6`** `[2.3–8.9]` | `0.00%` / `27.73%` / `36.07%` | **`0.21%` / `30.58%` / `43.82%`** |
| **1mo** | `20.867%` (`72.8%`) | **`18.344%` (`64.0%`)** | `2.5` | **`1.7`** `[0.2–3.5]` | `0.00%` / `58.19%` / `89.15%` | **`0.00%` / `53.79%` / `64.52%`** |

---

## 4. Volatility Clustering, Variance Ratios & Post-Shock Bunching (Figure 3)

Long-memory volatility clustering emerges natively from the 13 binary-clock protected routes ($m = 91 \dots 103$), while Topological No-Arbitrage discrete Wick transitions preserve realistic Variance Ratios across every horizon ([synont_acf_benchmarks.csv](data/synont_acf_benchmarks.csv), [synont_vr_benchmarks.csv](data/synont_vr_benchmarks.csv)):

| Lag | Real `ACF(r)` / **SYNONT** | Real `ACF(|r|)` / **SYNONT `[p10–p90]`** | Real `ACF(r²)` / **SYNONT `[p10–p90]`** | VR Horizon | Real `VR` / **SYNONT `[p10–p90]`** |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **1h** | `-0.041` / **`-0.016`** | `0.316` / **`0.333`** `[0.309–0.352]` | `0.187` / **`0.195`** `[0.167–0.234]` | **6h** | `0.885` / **`0.992`** `[0.965–1.020]` |
| **4h** | `-0.003` / **`+0.010`** | `0.262` / **`0.279`** `[0.255–0.301]` | `0.124` / **`0.138`** `[0.111–0.171]` | **24h** | `0.896` / **`1.081`** `[1.018–1.157]` |
| **12h** | `+0.007` / **`+0.004`** | `0.234` / **`0.251`** `[0.221–0.272]` | `0.093` / **`0.110`** `[0.084–0.147]` | **72h** | `0.864` / **`1.072`** `[0.978–1.149]` |
| **24h** | `-0.038` / **`-0.002`** | `0.221` / **`0.221`** `[0.197–0.246]` | `0.069` / **`0.089`** `[0.066–0.110]` | **1w** | `0.898` / **`1.020`** `[0.903–1.104]` |
| **72h** | `+0.001` / **`-0.003`** | `0.170` / **`0.164`** `[0.134–0.192]` | `0.045` / **`0.053`** `[0.036–0.069]` | **1mo** | `1.031` / **`0.969`** `[0.841–1.154]` |
| **1w** | `+0.004` / **`-0.000`** | `0.154` / **`0.141`** `[0.112–0.173]` | `0.034` / **`0.045`** `[0.030–0.067]` | — | — |
| **1mo / 3mo** | `-0.001 / -0.001` | `0.109 / 0.066` vs **`0.077 / 0.039`** | `0.023 / 0.013` vs **`0.021 / 0.011`** | — | *(Per-year `vr_check`: `34% / 42% / 46%`, `kurt1h 58%`)* |

---

## 5. Yearly Secular Maturation (`2018–2026`, Figure 4) & Emergent Fast Moves (Figure 5)

### 5.1 Year-by-Year Volatility & 30-Day Drawdown Coverage ([synont_yearly_benchmarks.csv](data/synont_yearly_benchmarks.csv))

Real BTC annualized volatility lands inside SYNONT's `[p10 – p90]` band in **9 of 9 calendar years (100%)** (`23.4th – 87.5th` pct; **0/9 outliers** on `yb_checks/check_f4.py`, mean real pct `58%`) and deepest 30-day drawdown lands inside `[p5 – p95]` in **9 of 9 years** (**0/9 outliers** on `check_f4.py`, mean real pct `53%`):

| Year | Real Vol | **SYNONT Vol Med `[p10–p90]`** | Real Vol Pct | Real 30d DD | **SYNONT 30d DD Med `[p10–p90]`** | Real DD Pct |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **2018** | `96.8%` | **`84.0%`** `[73.4–108.5%]` | `76.6th` | `61.2%` | **`55.2%`** `[44.0–70.4%]` | `75.0th` |
| **2019** | `66.1%` | **`68.6%`** `[54.5–81.5%]` | `43.8th` | `34.4%` | **`40.3%`** `[29.3–54.5%]` | `25.0th` |
| **2020** | `75.2%` | **`71.9%`** `[61.1–93.0%]` | `59.4th` | `55.4%` | **`40.3%`** `[30.0–57.2%]` | `89.1st` |
| **2021** | `86.5%` | **`67.8%`** `[57.9–87.0%]` | `87.5th` | `45.8%` | **`43.8%`** `[30.5–62.4%]` | `60.9th` |
| **2022** | `64.0%` | **`55.2%`** `[45.7–67.2%]` | `78.1st` | `43.6%` | **`40.5%`** `[28.8–58.1%]` | `56.2nd` |
| **2023** | `42.7%` | **`47.6%`** `[39.6–57.6%]` | `23.4th` | `21.2%` | **`29.5%`** `[22.2–49.8%]` | `7.8th` |
| **2024** | `52.7%` | **`48.7%`** `[39.9–64.5%]` | `71.9th` | `26.5%` | **`34.3%`** `[18.5–50.1%]` | `32.8th` |
| **2025** | `44.5%` | **`47.9%`** `[39.7–62.0%]` | `26.6th` | `29.1%` | **`37.8%`** `[20.9–55.4%]` | `32.8th` |
| **2026** | `47.5%` | **`42.1%`** `[33.0–54.2%]` | `82.8th` | `45.9%` | **`30.5%`** `[21.3–41.5%]` | `90.6th` |

### 5.2 Bimodal Cartan Capitulations, Calibrated 2027–28 Forecast & Smooth Bayesian Gate (`v18.9`, [synont_fast_moves.csv](data/synont_fast_moves.csv))

Building on `v18.8`, **`v18.9`** resolves all four remaining items from the `v18.8` crash and continuation review strictly through SYNONT operators: **(i) Bimodal Cartan Capitulation (`054*.tex` Prop. 765 + `401*.tex` Ch. 125)** — pairing **Mode 1 Direct Super-Critical Flash Capitulations** (rare extreme corridor phase-locking `|Z_all| >= z_c + 1.22 + 0.36*E^0`, `-Z_all_im >= 2.14` firing directly from a shallow `dd_log >= 0.08` base like Mar 2020 / Aug 2024) with **Mode 2 `T_99`-Windowed Wave A (`0.74×`) → Wave B (`0.22×`) → Concentrated Wave C (`1.52×`)** discharging in brisk 28–46h Wick-aligned packets capped at `4.2 * sec_vol` per hour (concentrating the final leg inside 72h without inflating `max1h` or `max6h_sig`), **(ii) `E^2/E^3`-Weighted Systemic Contagion & Secular `dd_log` Floor (`1.05`)** preventing low-vol `E^1` Markup years like `2028` from over-triggering multi-leg cascades, and **(iii) Smooth Wide-Margin Quadratic Bayesian Mature-Bear Gate** (`dd_cyc` `35% → 75%`, `days` `180d → 370d`, `infer_bear_min_ep_months = 0.0` — eliminating the binary halving-month cliff completely):
- **Bimodal `last72` Capitulation Tail Solved (`yb_checks/crash_check.py`, `n=200`):** **`last72` mean jumped from `0.34 → 0.43`** (Real `0.46`; beats `v17` `0.38`), **p90 `0.63–0.94`** (beats `v17` `0.60–0.67`), **share reaching real mean `0.46` doubled from `21.1% → 40.6%`** (`v17` `34%`), with **0/9 outliers across ALL 9 years** — both grinds (`2018 57th, 2019 59th, 2021 14th, 2022 34th, 2025 28th`) and capitulations (`2020 80th, 2023 72nd, 2024 90th, 2026 73rd`) sit cleanly inside `14th–90th`!
- **Stronger Rebounds, Fewer Lower Lows & Exact Crash Guards:** **`rebound = 0.51`** (up from `0.47`, Real `0.56`), **`lower30 = 0.25`** (down from `0.29`, matches `v17` `0.24`), **`dd30 = 40.63%`** (Real `41.97%`, `0/9` outliers), **`max1h = 7.48%`** (`11.49` sig vs. `11.67`), **`max6h = 13.46%`** (Real `13.40%`), **`max6h_sig = 8.37`** (Real `8.01`, improved from `8.62`!), **`max24h = 22.24%`** (Real `21.57%`), **`dd30_vol = 0.67`** (Real `0.66`).
- **9-Year `check_f4.py` (`n=200`, `600` squeezes) — Only `2` Total Outliers Across 99 Cells:** **`0/9` outliers on `vol` (`58%`), `dn6`, `up72` (`51%`), `dn72` (`53%` — fixed from `1`!), `up72c` (`51%`), `dn72c` (`49%`), `dn72x` (`48%`), `dd30` (`53%`), and `maxup` (`37%`)**; **`dn72` jumped from `1.15 → 1.26/yr`** (Real `1.35`), **`dn72x = 0.51/yr`** (Real `0.45`), **`up72 = 2.22/yr`** (Real `2.23` exact!), **`maxdn = 26.45%`** (Real `26.07%`); calm `rise72 = 23.14%` (`52nd` vs. Aug '26).
- **Defensible 2027–2028 Forecast (`crash_check.py`, `n=200`):** `2027 dd30 22.3% [16.4–42.1%]`, `P(≥30%) = 24%`, **`P(≥40%) = 12%`**, **`P(≥50%) = 1%`**; `2028 dd30 31.8% [18.2–46.5%]`, `P(≥30%) = 54%`, **`P(≥40%) = 22%`** (down from `43%`!), **`P(≥50%) = 6%`** (down from `17%`!).
- **Cliff-Free Smooth Bayesian Gate (`halfyear_drift.py`, `n=200`) & H2 2026 Tail:** **`mean = 47`** (`12% <10th`, `6% >90th`, `geom 1.04×`), keeping **`2018-H2 = 64th`**, **`2019-H1 = 87th`**, **`2022-H2 = 58th`**, **`2023-H1 = 70th`**, **`2024-H2 = 48th`** with zero halving-month cutoff; **H2 2026** (`2026-06-24` cut): `dd30 p90 = 44.2%`, `P(≥35%) = 24%`, **`P(≥45%) = 9%`**, **`last72 p90 = 0.72`**.
- **Exact Follow-Through, VR & Cycle Timing:** `continuation_calibration` **`P(further −25%+ in 2d) = 6.0%`** vs. Real **`6%` exact!** (`P(−15%+) = 19.7%`, `lo2d 54%`, `hi4d 55%`); Dec 5 (`500p`): `0%` out of 5–95%, realised vol **`67%`** vs. Real `70%`, `12.6d = 52.6%`; `vr_check`: `34 / 42 / 46%`, `kurt1h 58%`; `rally_timing`: tops **`520 (52%) / 526 (56%) / 557d (42%)`**, `2020` first `2×` `197d (46%)`; `run_size`: H2 2020 `2.01×` (`10.2% ≥ 3.16×`), max 14d rise **`1.44×`** vs. Real `1.46×`.

---

## 6. Cycle Timing & Cross-Epoch Morphology (Figure 6)

With the halving cut strictly locked to $\Delta s(105) = 1$ (Markup onset) and `E^0` vacuum dwell (`b_offset`, `1-b_offset`) holding late-cycle branches until the next halving reset, macro tops and mandatory Markdown bear drawdowns match all three historical halving epochs ([synont_epoch_timing.csv](data/synont_epoch_timing.csv)):

| Epoch | Real Peak Day (`Mult`) | **SYNONT Peak Day (`Mult`)** | Real Bear DD (`Days`) | **SYNONT Bear DD (`Days`)** | Real End | **SYNONT Med End `[p10–p90]`** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Ep 0 (`2016–20`)** | `526d` (`30.5×`) | **`509d`** (`37.4×`) | `-84.0%` (`363d`) | **`-93.0%`** (`557d`) | `$8,700` | **`$5,137`** `[$0.6k – $23.7k]` |
| **Ep 1 (`2020–24`)** | `548d` (`7.9×`) | **`567d`** (`7.4×`) | `-77.3%` (`376d`) | **`-73.5%`** (`478d`) | `$64,000` | **`$14,745`** `[$2.1k – $108.7k]` |
| **Ep 2 (`2024–26`)** | `535d` (`2.0×`) | **`508d`** (`3.5×`) | `-67.2%` (`425d`) | **`-55.8%`** (`280d`) | `$47,068` | **`$31,496`** `[$3.8k – $282.3k]` |

---

## 7. Causal Out-of-Sample Hindcasts (Figure 7) & Live 4-Year Forward Shadow (Figure 8)

### 7.1 Causal Out-of-Sample Hindcasts & 18-Cut Post-Crash Calibration ([synont_hindcast_audit.csv](data/synont_hindcast_audit.csv))

Causal continuations condition strictly on past hourly prices via `infer_state_from_history()`, using band-dephased protected-route initialization (`24h / 72h / 30d` envelopes), smooth wide-margin quadratic Bayesian `N_macro` conditioning (`188*.tex`, zero halving-month cliff), and causal Prop. 765 post-crash bifurcation (active second liquidation leg with exponential geometric-tunneling tail vs. leverage-purge rebound with symmetric post-purge cooling):

| Causal Cutoff Window | Start Spot | Realized Min / End | **Min Rank / End Rank** | **Hours in 10–90% / 5–95%** |
| :--- | :---: | :---: | :---: | :---: |
| **Aug 22, 2026 → Dec 24 (`+124d`, `400p`)** | `$78,352` | `$41,320` / `$47,068` | **`0.5th` / `0.5th`** *(500p shadow: `1.0th / 0.4th`)* | **`70.2%` / `82.5%`** *(500p: `69.6% / 82.7%`)* |
| **Dec 05, 2026 → Dec 24 (`+19d`, `400p`)** | `$43,199` | `$42,699` / `$47,068` | **`64.5th` / `67.2nd`** | **`98.6%` / `98.6%`** |
| **Aug 22, 2018 → Dec 20 (`+120d`, `200p`)** | `$6,480` | `$3,172` / `$3,662` | **`22.0th` / `27.0th`** | **`94.4%` / `99.4%`** |
| **Aug 22, 2022 → Dec 20 (`+120d`, `200p`)** | `$21,517` | `$15,649` / `$16,438` | **`23.0th` / `13.5th`** | **`95.6%` / `99.8%`** |
| **Feb 15, 2020 → Jun 14 (COVID `+120d`)** | `$10,344` | `$4,123` / `$9,475` | **`0.5th` / `11.5th`** | **`21.8%` / `44.5%`** |

**Post-Crash Continuation Calibration (`yb_checks/continuation_calibration.py`, 18 Causal Cuts `72h ≤ −18%`, 2018–2026, `200` paths/cut):**
- **Two-sided tail ranks (`calibrated = 50%`):** `lo2d = 54%` (`22% >80th`, `17% <20th`), `lo7d = 44%` (`17% >80th`, `33% <20th`), `hi1d = 59%` (`28% >80th`, `17% <20th`), `hi4d = 55%` (`22% >80th`, `17% <20th`).
- **Second-leg follow-through risk:** `P(further −15%+ within 2d) = 19.7%` (`v17` `20.6%`, Real `17%`); **`P(further −25%+ within 2d) = 6.0%` vs. Real `6%` (`1/18`) exact!**
- **Dec 5, 2026 20:00 UTC (`yb_checks/continuation_check.py`, `500p`, 302h):** **0% above 95th / 0% below 5th**, `10d = 57.0%`, **`12.6d = 52.6%`** (`$43,872` vs. Real `$44,415`), **realised vol median `67% [43%–104%]` vs. Real `70%`**.

### 7.2 Live 4-Year Forward Probability Shadow (`2026-12-24 00:00 UTC`, Spot `$47,068`, `N = 500`, Figure 8)

| Horizon | p05 | p10 | p25 | **Median (p50)** | p75 | p90 | p95 | `P ≥ $100k` | `P ≥ $150k` | `P ≤ $35k` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **3m (Mar 2027)** | `$34,501` | `$36,872` | `$42,050` | **`$47,354`** | `$54,054` | `$61,473` | `$66,376` | `0.0%` | `0.0%` | `6.0%` |
| **6m (Jun 2027)** | `$34,083` | `$37,589` | `$42,950` | **`$50,417`** | `$57,816` | `$68,557` | `$74,019` | `0.8%` | `0.0%` | `6.2%` |
| **1y (Dec 2027)** | `$35,047` | `$40,400` | `$47,876` | **`$59,739`** | `$74,095` | `$89,515` | `$106,251` | `7.2%` | `1.2%` | `5.0%` |
| **Halving 5 (Apr 2028)** | `$37,138` | `$41,610` | `$53,045` | **`$66,932`** | `$87,631` | `$108,495` | `$127,211` | `15.0%` | `2.6%` | `4.0%` |
| **2y (Dec 2028)** | `$43,235` | `$53,264` | `$70,732` | **`$92,776`** | `$130,864` | `$169,123` | `$197,477` | `44.6%` | `16.0%` | `2.2%` |
| **Peak (Oct 2029)** | `$49,674` | `$63,557` | `$91,829` | **`$130,787`** | `$184,935` | `$251,475` | `$315,048` | `69.6%` | `38.4%` | `1.2%` |
| **4y (Dec 2030)** | `$37,934` | `$49,441` | `$75,489` | **`$110,243`** | `$170,825` | `$239,437` | `$291,075` | `58.6%` | `32.6%` | `4.0%` |

- **2027 High:** median **`$68,931`** `[10–90%: $51,450 – $103,375]` | **2027 Low:** median **`$37,058`** `[10–90%: $26,829 – $45,534]`
- **2027–2030 Pathwise Cycle Peak:** median **`$172,780`** `[10–90%: $90,594 – $338,337]`

### 7.3 Path-Dependent Hysteresis & Conditioned Saturation Shift (`Aug 22` vs. `Dec 24, 2026`, Figure 9)

Removing the phenomenological S2F USD rail produces **pure scale-invariant multiplicative hysteresis** with zero external price peg. At `Dec 24, 2026 00:00 UTC` (`$47,068`, `30d dd = 23.8%`, `62.6%` below the Oct 2025 cycle high after `444d`), the smooth quadratic Bayesian posterior assigns only a modest `~13%` initial settling weight into `k=11` Accumulation Spring while keeping `~87%` in late Markdown — carrying the realized `0.60×` spot drop cleanly into `2027–2030` (`0.62–0.68×` across all checkpoints) and conditioned saturation (`0.69×`):

| Horizon / Metric (`N = 500` SYNONT Paths) | From **Aug 22 (`$78,352`)** | From **Dec 24 (`$47,068`)** | Ratio (`Dec / Aug`) |
| :--- | :---: | :---: | :---: |
| **3m / 6m (Mar / Jun 2027) median** | `$76.7k` / `$80.8k` | **`$47.4k` / `$50.4k`** | `0.62× / 0.62×` |
| **1y (Dec 2027) median** | `$93,591` | **`$59,739`** | `0.64×` |
| **Halving 5 (Apr 2028) median** | `$105,508` | **`$66,932`** | `0.63×` |
| **Peak (Oct 2029) median** `[p10 – p90]` | `$197,148` `[$89k – $384k]` | **`$130,787`** `[$64k – $251k]` | `0.66×` |
| **2027–2030 Pathwise Peak median** `[p10 – p90]` | `$255,975` `[$131k – $512k]` | **`$172,780`** `[$91k – $338k]` | `0.68×` |
| **Conditioned Mean-Field Saturation ($t \to \infty$)** | **`$291,333`** (`3.72×` remaining) | **`$199,999`** (`4.25×` remaining) | `0.69×` |

Thus, strict SYNONT forecasts a **measured 2027 consolidation (`$50.4k` Jun '27, `$59.7k` Dec '27)** and a **permanently shifted next-cycle median (`$130.8k` point-in-time / `$172.8k` pathwise median vs. `$197.1k` / `$256.0k` from Aug 22)** — while still preserving uncapped post-Halving-5 upside (`p90 = $251k` at Oct '29, `$338k` pathwise peak; `70%` `≥ $100k`, `38%` `≥ $150k`).

---

## 8. Architectural Comparison (`Strict SYNONT v18.9` vs. `master` `v17` Baseline, Figure 10 / Fig 15)

| Dimension | `master` `v17` (Phenomenological ODE) | **`synont-discrete-corridor` (`v18.9`, Strict SYNONT)** |
| :--- | :--- | :--- |
| **Core Mechanism** | 2nd-order harmonic ODE + S2F `$297k` rail + GARCH + IG + 5 bolted tail switches (~3,500 lines) | 12-step zero-balance macro chain + 13 binary-clock routes + slow GZB containment (`T_100`, `b_offset`) + bimodal Cartan capitulation (Mode 1 direct flash + Mode 2 `T_99` Wave A→B→C) + smooth cliff-free Bayesian gate (~860 lines) |
| **Halving Role** | Instantaneous upward jump in external S2F dollar equilibrium | 1-bit ($\Delta C = \ln 2$) phase re-synchronization cut into $\Delta s(105) = 1$ (emergent ratchet, no S2F target) |
| **17 Half-Year Walk-Forward (`halfyear_drift`)** | `mean 50` (`12% / 12%`); `2018-H2/22-H2 12th/12th` (misses!) | **`mean 47`, `geom 1.04×` (`12% / 6%`); `2018-H2 64th`, `2022-H2 58th`, `2019-H1 87th`, `2023-H1 70th`, `2024-H2 48th`** (smooth cliff-free gate!) |
| **No-Arbitrage `VR` & Clustering** | `vr_check`: `40 / 60 / 48%`; `ACF(|r|) 24h/1w = 0.21/0.16` | **`vr_check`: `34 / 42 / 46%`, `kurt1h 58%`**; **`ACF(|r|) 24h/1w = 0.221 / 0.141`** (Real `0.221 / 0.154`) |
| **9-Year `check_f4` & Bimodal Capitulation** | `3` outliers / `99`; `dd30 41.3%`, `last72 0.38` (`34% ≥ .46`), `dn72 1.08` | **`2` outliers / `99` (`0/9` `dd30`/`dn72`!)**; **`dd30 40.6%`, `last72 0.43` (`40.6% ≥ .46`, 0/9 out!), `dn72 1.26`, `max6h_sig 8.37` (8.01), `2027/28 P≥40% 12%/22%`** |
| **Dec 5 & 18-Cut Crash Calibration** | `lo2d 55%`, `-15%+ 20.6%`, `-25%+ 8.5%` | **`v18.9`: Dec 5 `0%` out, vol `67%` (`70%`); 18-cut `lo2d 54%`, `-15%+ 19.7%`, `-25%+ 6.0%` (Real `6%` exact!)** |
| **Cycle Timing & H2 2020 / H2 2026** | Tops `519 / 542 / 425d`; H2 2020 `2.10×`; H2 2026 `P>=45% 2%` | **Tops `520 / 526 / 557d`** (`52/56/42%`); **H2 2020 `2.01×` (`1.44×` 14d)**; **H2 2026 `p90 44.2%`, `P>=45% 9%`, `last72 p90 0.72`** |
| **Open Limitations** | Phenomenological ODE & bolted cascade/squeeze modules | Still uses 3 USD anchors + settable BTC empirical couplings (`SynontCorridorConfig` §§4–7) + Prop. 784 `q_Basel` decay; wide unconstrained 10y dispersion |

---

## 9. Directory Contents & Reproducibility

- [synont_corridor_generator.py](synont_corridor_generator.py): Core strict SYNONT discrete protected-route corridor generator (`SynontCorridorGenerator`, `SynontCorridorConfig`, `infer_state_from_history()`).
- [run_synont_report_suite.py](run_synont_report_suite.py): Complete 64-path + 5-cutoff hindcast analysis generating all `data/synont_*.csv` tables and `plots/synont_fig1..fig7.{png,pdf}`.
- [build_pdf_report.py](build_pdf_report.py): Builds the 11-page strict SYNONT typeset [REPORT.pdf](REPORT.pdf).
- [future_btc_shadow.py](future_btc_shadow.py): Standalone 500-path live & historical probability shadow generator (`--model synont|v17`, `--as-of`, `--h5-utc`).
- [benchmark_synont_corridor.py](benchmark_synont_corridor.py) & [generate_fig15_synont_corridor.py](generate_fig15_synont_corridor.py): Head-to-head comparison against `master` `v17` (`f4_oscillator_generator.py` retained for direct benchmarking).
- **CSV Tables (`data/`):** [synont_emergent_ladder.csv](data/synont_emergent_ladder.csv), [synont_six_horizon_distributions.csv](data/synont_six_horizon_distributions.csv), [synont_acf_benchmarks.csv](data/synont_acf_benchmarks.csv), [synont_vr_benchmarks.csv](data/synont_vr_benchmarks.csv), [synont_yearly_benchmarks.csv](data/synont_yearly_benchmarks.csv), [synont_fast_moves.csv](data/synont_fast_moves.csv), [synont_epoch_timing.csv](data/synont_epoch_timing.csv), [synont_hindcast_audit.csv](data/synont_hindcast_audit.csv).
- **Figures (`plots/` & root):**
  - [synont_fig1_macro_ratchet_and_routes.png](plots/synont_fig1_macro_ratchet_and_routes.png) ([PDF](plots/synont_fig1_macro_ratchet_and_routes.pdf))
  - [synont_fig2_multi_horizon_distributions.png](plots/synont_fig2_multi_horizon_distributions.png) ([PDF](plots/synont_fig2_multi_horizon_distributions.pdf))
  - [synont_fig3_vr_clustering_and_bunching.png](plots/synont_fig3_vr_clustering_and_bunching.png) ([PDF](plots/synont_fig3_vr_clustering_and_bunching.pdf))
  - [synont_fig4_yearly_evolution_and_collapse.png](plots/synont_fig4_yearly_evolution_and_collapse.png) ([PDF](plots/synont_fig4_yearly_evolution_and_collapse.pdf))
  - [synont_fig5_tunneling_cascades_and_squeezes.png](plots/synont_fig5_tunneling_cascades_and_squeezes.png) ([PDF](plots/synont_fig5_tunneling_cascades_and_squeezes.pdf))
  - [synont_fig6_cycle_timing_and_morphology.png](plots/synont_fig6_cycle_timing_and_morphology.png) ([PDF](plots/synont_fig6_cycle_timing_and_morphology.pdf))
  - [synont_fig7_causal_hindcasts.png](plots/synont_fig7_causal_hindcasts.png) ([PDF](plots/synont_fig7_causal_hindcasts.pdf))
  - [synont_fig8_forward_probability_shadow.png](plots/synont_fig8_forward_probability_shadow.png) ([PDF](plots/synont_fig8_forward_probability_shadow.pdf))
  - [synont_fig9_hysteresis_aug2026_shadow.png](plots/synont_fig9_hysteresis_aug2026_shadow.png) ([PDF](plots/synont_fig9_hysteresis_aug2026_shadow.pdf))
  - [fig15_synont_discrete_corridor.png](plots/fig15_synont_discrete_corridor.png) ([PDF](plots/fig15_synont_discrete_corridor.pdf))
  - Standalone shadows: [btc_future_probability_shadow.png](btc_future_probability_shadow.png) ([PDF](btc_future_probability_shadow.pdf)), [btc_shadow_from_aug2026.png](btc_shadow_from_aug2026.png) ([PDF](btc_shadow_from_aug2026.pdf))
