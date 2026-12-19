"""
Generates a Publication-Grade Multi-Page Typeset PDF Report (REPORT.pdf)
with Rendered Mathematical Formulas, Styled Tables, and All 8 Figures.
========================================================================
Output: /home/michwill/btc_f4_oscillator_simulator/REPORT.pdf
"""

import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.image as mpimg
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import FancyBboxPatch

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PLOTS_DIR = os.path.join(BASE_DIR, "plots")
DATA_DIR = os.path.join(BASE_DIR, "data")
PDF_OUT = os.path.join(BASE_DIR, "REPORT.pdf")

plt.rcParams["mathtext.fontset"] = "cm"
plt.rcParams["font.family"] = "DejaVu Serif"


def new_a4_page():
    fig = plt.figure(figsize=(8.27, 11.69), dpi=300)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    return fig, ax


def draw_header_footer(ax, page_num: int, total_pages: int, section_title: str):
    # Top rule & header
    ax.plot([0.06, 0.94], [0.955, 0.955], color="#0277BD", linewidth=1.2)
    ax.text(
        0.06,
        0.963,
        "F4 Step-Equilibrium Noisy Oscillator Simulator",
        fontsize=7.3,
        color="#455A64",
        fontweight="bold",
    )
    ax.text(
        0.94,
        0.963,
        section_title,
        fontsize=7.3,
        color="#0277BD",
        horizontalalignment="right",
        fontstyle="italic",
    )
    # Bottom rule & footer
    ax.plot([0.06, 0.94], [0.038, 0.038], color="#BDBDBD", linewidth=0.8)
    ax.text(
        0.06,
        0.023,
        "Treatise Reference: The Living Tree of the Zero Universe (https://synont.com) — 043, 292, 265, 262, 054 & 223*.tex",
        fontsize=6.3,
        color="#0277BD",
        fontweight="bold",
    )
    ax.text(
        0.94,
        0.023,
        f"Page {page_num} of {total_pages}",
        fontsize=7.6,
        color="#263238",
        horizontalalignment="right",
        fontweight="bold",
    )


def draw_formula_box(ax, y_top: float, height: float, title: str, lines: list, bg="#F3E5F5", edge="#6A1B9A", title_size: float = 9.0):
    box = FancyBboxPatch(
        (0.06, y_top - height),
        0.88,
        height,
        boxstyle="round,pad=0.012",
        facecolor=bg,
        edgecolor=edge,
        linewidth=1.2,
    )
    ax.add_patch(box)
    ax.text(0.075, y_top - 0.016, title, fontsize=title_size, fontweight="bold", color=edge, verticalalignment="top")
    y_curr = y_top - 0.042
    for text_line, fsize, dy in lines:
        ax.text(0.078, y_curr, text_line, fontsize=fsize, color="#1A1A1A", verticalalignment="top")
        y_curr -= dy


def draw_styled_table(
    ax,
    y_top: float,
    height: float,
    headers: list,
    rows: list,
    col_widths: list,
    title: str = "",
    font_size: float = 7.2,
    title_size: float = 7.8,
):
    if title:
        ax.text(0.06, y_top, title, fontsize=title_size, fontweight="bold", color="#0D47A1", verticalalignment="bottom")
        y_top -= 0.008

    tbl_ax = ax.figure.add_axes([0.06, y_top - height, 0.88, height])
    tbl_ax.axis("off")
    table = tbl_ax.table(
        cellText=rows,
        colLabels=headers,
        colWidths=col_widths,
        loc="center",
        cellLoc="center",
        bbox=[0, 0, 1, 1],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(font_size)

    for (r_idx, c_idx), cell in table.get_celld().items():
        cell.set_edgecolor("#CFD8DC")
        cell.set_linewidth(0.6)
        if r_idx == 0:
            cell.set_facecolor("#0277BD")
            cell.get_text().set_color("white")
            cell.get_text().set_weight("bold")
        elif r_idx % 2 == 0:
            cell.set_facecolor("#F5F7F8")
        else:
            cell.set_facecolor("white")


def embed_plot_image(fig, y_bottom: float, height: float, png_name: str, caption: str, caption_size: float = 7.3):
    img_path = os.path.join(PLOTS_DIR, png_name)
    img = mpimg.imread(img_path)
    img_ax = fig.add_axes([0.055, y_bottom, 0.89, height])
    img_ax.imshow(img)
    img_ax.axis("off")
    fig.axes[0].text(
        0.50,
        y_bottom - 0.008,
        caption,
        fontsize=caption_size,
        color="#263238",
        horizontalalignment="center",
        verticalalignment="top",
        fontstyle="italic",
    )


def build_pdf():
    total_pages = 17
    with PdfPages(PDF_OUT) as pdf:
        # =====================================================================
        # PAGE 1: Title, Abstract, Logical Derivation Chain & Saturation Formula
        # =====================================================================
        fig, ax = new_a4_page()
        draw_header_footer(ax, 1, total_pages, "1. Executive Summary & Theoretical Derivation Chain")

        ax.text(
            0.50,
            0.925,
            r"The $F_4$ Step-Equilibrium Noisy Oscillator & Multi-Scale",
            fontsize=15.5,
            fontweight="bold",
            color="#0D47A1",
            horizontalalignment="center",
        )
        ax.text(
            0.50,
            0.898,
            "Microstructure Simulator for Bitcoin",
            fontsize=15.5,
            fontweight="bold",
            color="#0D47A1",
            horizontalalignment="center",
        )
        ax.text(
            0.50,
            0.873,
            r"Derived from The Living Tree of the Zero Universe (https://synont.com) | Verified Against Binance BTCUSDT (2017–2026)",
            fontsize=8.0,
            color="#0277BD",
            fontweight="bold",
            horizontalalignment="center",
        )

        # Abstract / Executive Summary Box
        draw_formula_box(
            ax,
            y_top=0.852,
            height=0.232,
            title="Executive Summary: Treatise-Anchored F4 Architecture (See Page 13 for Baseline & Provenance Audit)",
            lines=[
                (
                    r"1. Halving S2F Step-Shift Driving an Anharmonic $F_4$ Oscillator ($T_H = 35,064\,\mathrm{h}$, $m = 105 = 3\cdot 5\cdot 7$):",
                    8.3,
                    0.021,
                ),
                (
                    r"   Each halving shifts log-equilibrium price instantaneously by $\Delta x_k = (x_2 - x_*)\,(6/\pi^2)^k \ln 2$. Because the prior",
                    7.9,
                    0.018,
                ),
                (
                    r"   4-year oscillation is $95.1\%$ damped ($b^3 \approx 0.049$), the post-halving price becomes the bottom ($\delta(0^+)=-\Delta x_k$) of a new wave.",
                    7.9,
                    0.022,
                ),
                (
                    r"2. Finite Purchasing-Power Saturation Ceiling ($P_{\mathrm{eq}}^{(\infty)} \approx \mathrm{USD}\ 296,992$ in Constant 2016 USD, Theorems 771 & 777):",
                    8.3,
                    0.020,
                ),
                (
                    r"   Since $q_{\mathrm{Basel}} = 1/\zeta(2) = 6/\pi^2 \approx 0.607927 < 1$, the infinite geometric series of all future halvings converges to:",
                    7.9,
                    0.023,
                ),
                (
                    r"   $\Delta x_\infty = \sum_{k=0}^\infty \Delta x_k = \frac{(x_2 - x_*)\ln 2}{1 - 6/\pi^2} \approx 6.1244925 \;\Rightarrow\; P_{\mathrm{eq}}^{(\infty)} = 650 \cdot e^{6.1244925} \approx \mathrm{USD}\ 296,992 \;\; (\mathrm{Cap} \approx \mathrm{USD}\ 6.24\,\mathrm{T}).$",
                    8.2,
                    0.038,
                ),
                (
                    r"3. Q1 2024 Spot ETF Pre-Halving Front-Running (Theorem 778) & Fast-Not-Instant Cascades (Eq. 186.16):",
                    8.3,
                    0.020,
                ),
                (
                    r"   Q1 2024 Spot ETF inflows ($m=101 = 2,190\,\mathrm{h}$) absorbed the continuous charge drainage share $14/17 \approx 82.35\%$ of $\Delta x_2$ pre-halving.",
                    7.9,
                    0.020,
                ),
            ],
            bg="#E3F2FD",
            edge="#0277BD",
        )

        # Axioms & What Follows From What Box
        draw_formula_box(
            ax,
            y_top=0.602,
            height=0.312,
            title=r"Theoretical Derivation Chain: What Follows From What ($\alpha \to x_* \to F_4$ Root Lattice)",
            lines=[
                (
                    r"• Axiom 1 — Fine-Structure Self-Closure Floor (Thm. 764):  $\alpha^{-1} = 137 + \frac{4\ln 2}{77} \approx 137.036008 \;\Rightarrow\; x_* = \alpha^{x_*} \approx 0.26778532$",
                    8.0,
                    0.025,
                ),
                (
                    r"  $\Longrightarrow$ Vacuum Half-Offset & Triage Levels (Thms. 768 & 783):  $b = \frac{1-x_*}{2} \approx 0.36610734, \quad 1 - b = \frac{1+x_*}{2} \approx 0.63389266$",
                    8.0,
                    0.024,
                ),
                (
                    r"  $\Longrightarrow$ Retail Stop-Hunt Sweep Gap (Theorem 779(i), Eq. 187.3):  $\Delta_{\mathrm{sweep}} = (1 - b) - \phi^{-1} \approx 0.01585867 \; (1.586\%)$",
                    8.0,
                    0.025,
                ),
                (
                    r"• Axiom 2 — Exceptional Lie Algebra $F_4$ ($\mathrm{rank}=4, \; h_{\mathrm{Cox}}=12, \; \dim=52, \; |\Phi^+|=24$):",
                    8.1,
                    0.024,
                ),
                (
                    r"  $\Longrightarrow$ Cartan Condition Number & Corridor Half-Width (Eq. 186.2):  $\kappa = \cot^2(\pi/24) - 1 \approx 56.69548, \quad \Delta\rho_{1/2} = \frac{1}{\sqrt{2\kappa}} \approx 0.093903$",
                    7.9,
                    0.024,
                ),
                (
                    r"  $\Longrightarrow$ Rozhdestvensky Hook Ratio (Eq. 187.4) & Cartan Skew (Eq. 186.30):  $R_{\mathrm{Rayleigh}} = \frac{\Delta_{\mathrm{sweep}}}{\Delta\rho_{1/2}} \approx 0.16888, \quad \mathcal{A}_{23} = \frac{2-1}{12+1} = \frac{1}{13}$",
                    7.9,
                    0.024,
                ),
                (
                    r"  $\Longrightarrow$ Chevalley Knight-Jump Gap vs. Charge Drainage (Eq. 186.16):  $f_{\mathrm{gap}} = \frac{h_{\mathrm{Cox}}^2}{816} = \frac{144}{816} = \frac{3}{17} \; (17.65\%), \quad f_{\mathrm{drain}} = \frac{14}{17} \; (82.35\%)$",
                    7.9,
                    0.024,
                ),
                (
                    r"  $\Longrightarrow$ Spatial Credit Root & Inverse-Cubic Return Tail (Eq. 186.29):  $x_2 = 2 + \sqrt{3} \approx 3.73205 \;\Rightarrow\; \alpha_{\mathrm{tail}} = x_2 - 1 = 1 + \sqrt{3} \approx 2.73205$",
                    7.9,
                    0.024,
                ),
                (
                    r"  $\Longrightarrow$ Elastic-to-Cascade Crossover Invariant (Thm. 774(ii), Eq. 186.44):  $z_c = \frac{x_c(T)}{\sigma(T)} = \sqrt{3} \;\Rightarrow\; T_{\mathrm{rel}}(\sqrt{3}) = \frac{1}{1+3} = \frac{1}{\mathrm{rank}(F_4)} = \frac{1}{4}$",
                    7.9,
                    0.025,
                ),
                (
                    r"  $\Longrightarrow$ Continuous Secular Volatility Law:  $\sigma_{\mathrm{base}}(t) = \sigma_0\,[x_* + (1 - x_*)\,2^{-t/T_H}] \;\longrightarrow\; x_*\,\sigma_0 \approx 29.46\%/\mathrm{yr}$",
                    7.9,
                    0.024,
                ),
            ],
            bg="#F3E5F5",
            edge="#6A1B9A",
        )

        # Parameter Audit Summary Table
        audit_headers = ["Parameter", "Treatise Algebraic Formula", "Exact Value", "Classification / Source"]
        audit_rows = [
            ["x_star, b_offset, 1-b", r"$x_* = \alpha^{x_*}, \; b=(1-x_*)/2, \; 1-b=(1+x_*)/2$", "0.2678, 0.3661, 0.6339", "Hard-Set (Thms. 764, 768, 783)"],
            ["x2_leverage, df_f4", r"$x_2 = 2+\sqrt{3}, \; \alpha_{\mathrm{tail}} = \nu = 1+\sqrt{3}$", "3.7321, 2.7321", "Hard-Set (Thm. 770(ii), Eq. 186.29)"],
            ["xc_sigma_ratio", r"$x_c(T)/\sigma(T) = \sqrt{3} \; (T_{\mathrm{rel}}=1/4)$", "1.732051", "Hard-Set (Thm. 774(ii), Eq. 186.44)"],
            ["kappa_f4, delta_rho_half", r"$\kappa = \cot^2(\pi/24)-1, \; \Delta\rho_{1/2} = 1/\sqrt{2\kappa}$", "56.6955, 0.09390", "Hard-Set (Thm. 763(i), Eq. 186.2)"],
            ["cartan_skew, knight_gap", r"$\mathcal{A}_{23} = 1/13, \; f_{\mathrm{gap}} = 3/17, \; f_{\mathrm{drain}} = 14/17$", "0.0769, 0.1765, 0.8235", "Hard-Set (Eqs. 186.30 & 186.16)"],
            ["rayleigh_hook, q_basel", r"$R_{\mathrm{Rayleigh}} = \Delta_{\mathrm{sweep}}/\Delta\rho_{1/2}, \; q = 6/\pi^2$", "0.16888, 0.60793", "Hard-Set (Eqs. 187.4 & 187.20)"],
            ["rung_taus, root_split", r"Long $\{16\mathrm{d},91\mathrm{d}\}$: $\mathrm{LN}(b)$; Short $\{1\mathrm{h},4\mathrm{h},36\mathrm{h}\}$: $\mathrm{IG}$", "24 Long / 24 Short", "Hard-Set (Eq. 16.19 & Thm. 770)"],
            ["initial_price, sigma0", r"$P_{\mathrm{base}}(t_0=\mathrm{Jul\ 2016}), \; \sigma_0(\mathrm{Epoch\ 0})$", "$650.00, 1.175%/h", "ONLY 2 Dimensional Unit Anchors"],
        ]
        draw_styled_table(
            ax,
            y_top=0.268,
            height=0.215,
            headers=audit_headers,
            rows=audit_rows,
            col_widths=[0.20, 0.34, 0.18, 0.28],
            title="Table 1: Complete Parameter Audit of f4_oscillator_generator.py",
            font_size=7.4,
        )
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 2: End-Result Algorithm Recipe & Figure 1 (Macro Trajectory)
        # =====================================================================
        fig, ax = new_a4_page()
        draw_header_footer(ax, 2, total_pages, "2. End-Result Simulation Recipe & Macro Oscillator Trajectory")

        draw_formula_box(
            ax,
            y_top=0.935,
            height=0.275,
            title="End-Result 6-Step Hourly Simulation Recipe (Implemented in f4_oscillator_generator.py)",
            lines=[
                (
                    r"Step 1 (S2F Equilibrium Staircase):  $x_{\mathrm{eq}}^{(k)} = \ln P_{\mathrm{base}} + \sum_{j=0}^k (x_2 - x_*)\left(\frac{6}{\pi^2}\right)^j \ln 2 \quad (k = \lfloor t / 35,064\,\mathrm{h} \rfloor; \;\; \frac{14}{17}\Delta x_2 \;\mathrm{front\text{-}run\ in\ Q1\ 2024}).$",
                    8.4,
                    0.036,
                ),
                (
                    r"Step 2 (Orthogonal $F_4$ Root-Split Volatility):  $V_{\mathrm{long}} = e^{2b g_{\mathrm{long}} - 2b^2}$ (16d, 91d);  $g_{\mathrm{short}} = \sqrt{\frac{1}{2}}\eta_{1\mathrm{h}} + \sqrt{b}z_{4\mathrm{h}} + \sqrt{\frac{x_*}{2}}z_{36\mathrm{h}} \;\Rightarrow\; V_{\mathrm{short}} = \mathrm{IG}_{\nu/2}^{\leq 3}(g_{\mathrm{short}}).$",
                    7.4,
                    0.038,
                ),
                (
                    r"Step 3 (Continuous Halving Decay & $\sigma_t$):  $\sigma_{\mathrm{base}}(t) = \sigma_0\left[x_* + (1-x_*)\,2^{-t/T_H}\right], \quad \sigma_t = \sigma_{\mathrm{base}}(t)\sqrt{M_{\mathrm{phase}}(t)\,V_{\mathrm{long}}\,V_{\mathrm{short}}\,G_t}, \quad u_t = \sigma_t \epsilon_t.$",
                    7.8,
                    0.038,
                ),
                (
                    r"Step 4 (Fast Cascade & $D_1$ Hook):  If $|u_t| > \sqrt{3}\sigma_t$: $Q_{\mathrm{hook}} \leftarrow Q_{\mathrm{hook}} - R_{\mathrm{Rayleigh}}\left(x_* u_t + \frac{1}{2}\mathrm{sgn}(u_t)(|u_t|-\sqrt{3}\sigma_t)\right); \;\; \Delta x_{\mathrm{stoch}} = u_t + x_* Q_{\mathrm{hook}} - \frac{1}{2}\Delta_{\mathrm{sweep}}u_{t-1}.$",
                    7.7,
                    0.038,
                ),
                (
                    r"Step 5 (Anharmonic $F_4$ Oscillator):  $\omega_{\mathrm{eff}}^2(\delta_t) = \frac{\omega_{\mathrm{fast}}^2}{1 + 2(x_2 - x_*)\delta_t^2}, \quad v_{t+1} = v_t - \omega_{\mathrm{eff}}^2(\delta_t)\delta_t - 2(1-x_*)\zeta_{F_4}\omega_{\mathrm{eff}}(\delta_t)v_t - (1-b)\omega_{\mathrm{fast}}^2 e_t.$",
                    8.4,
                    0.038,
                ),
                (
                    r"Step 6 (Total Log-Price Update):  $x_{t+1} = x_t + v_{t+1} + \Delta x_{\mathrm{ETF}}(t) - \frac{14}{13}\lambda_{\mathrm{annual}}(1 + b\kappa e_t^2)e_t + \Delta x_{\mathrm{stoch}}(t), \quad P_{t+1} = \exp(x_{t+1}).$",
                    8.4,
                    0.035,
                ),
            ],
            bg="#E8F5E9",
            edge="#2E7D32",
        )

        embed_plot_image(
            fig,
            y_bottom=0.075,
            height=0.565,
            png_name="fig1_f4_step_oscillator_trajectory.png",
            caption=r"Figure 1: Bitcoin as a noisy underdamped $F_4$ anharmonic oscillator driven by Halving S2F step-shifts (2016–2032).",
        )
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 3: Asymptotic Saturation Table, Figure 2 & Figure 3
        # =====================================================================
        fig, ax = new_a4_page()
        draw_header_footer(ax, 3, total_pages, "3. Asymptotic Saturation Table, Sharp Cascades & Volatility Clustering")

        df_sat = pd.read_csv(os.path.join(DATA_DIR, "saturation_epochs_table.csv"))
        sat_headers = [
            "Halving Epoch",
            "S2F",
            r"Step $\Delta x_k$",
            "Mult.",
            r"$P_{\mathrm{eq}}$ (2016 USD)",
            "Mania Peak",
            "Bear Trough",
            "% Ceiling",
            "Base Vol",
        ]
        sat_rows = []
        for _, r in df_sat.iloc[[0, 1, 2, 3, 4, 5, 6, 8, 10, 11]].iterrows():
            s2f_str = r"$\infty$" if r["S2F_Ratio"] > 1e8 else f"{r['S2F_Ratio']:.0f}"
            ep_str = str(r["Epoch_k"]).replace("k->inf (Asymptotic Saturation)", r"$k\to\infty$ (Saturation)")
            sat_rows.append([
                ep_str,
                s2f_str,
                f"{r['Step_Delta_x_k']:.3f}",
                f"{r['Step_Multiplier']:.2f}x",
                f"USD {r['P_eq_USD']:,.0f}",
                f"USD {r['Mania_Peak_USD']:,.0f}",
                f"USD {r['Bear_Trough_USD']:,.0f}",
                f"{r['Pct_of_Asymptotic_Ceiling']:.2f}%",
                f"{r['Base_Annual_Vol_Pct']:.1f}%",
            ])
        draw_styled_table(
            ax,
            y_top=0.928,
            height=0.220,
            headers=sat_headers,
            rows=sat_rows,
            col_widths=[0.21, 0.07, 0.09, 0.08, 0.14, 0.12, 0.12, 0.09, 0.08],
            title=r"Table 2: Epoch-by-Epoch Convergence to Bitcoin's Purchasing-Power Saturation Ceiling ($P_{\mathrm{eq}}^{(\infty)} = \mathrm{USD}\ 296,992$)",
            font_size=7.0,
        )

        embed_plot_image(
            fig,
            y_bottom=0.385,
            height=0.300,
            png_name="fig2_sharp_changes_fast_not_instant.png",
            caption=r"Figure 2: Fast-not-instant sharp price changes ($3/17$ Knight gap $+ 14/17$ intra-hour charge drainage $+ 16.89\%$ Rozhdestvensky $D_1$ hook).",
        )

        embed_plot_image(
            fig,
            y_bottom=0.068,
            height=0.295,
            png_name="fig3_correlation_and_acf_analysis.png",
            caption=r"Figure 3: Multi-scale volatility clustering $|r_t|$ ACF (1h to 90d), Variance Ratio $VR(\tau)$, and Cartan $\mathcal{A}_{23}=1/13$ downside leverage skew.",
        )
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 4: Figure 4 (6-Horizon Deep-Tail Distributions & Crossover Handoff)
        # =====================================================================
        fig, ax = new_a4_page()
        draw_header_footer(ax, 4, total_pages, "4. Multi-Horizon Deep-Tail Return Distributions (1h to 1mo)")

        embed_plot_image(
            fig,
            y_bottom=0.255,
            height=0.680,
            png_name="fig4_multi_horizon_distributions.png",
            caption=r"Figure 4: Six-horizon deep-tail return distributions (1h, 4h, 12h, 1d, 3d, 1w) showing the Lorentzian-to-Power-Law crossover $x_c(T) = \sqrt{3}\,\sigma(T)$.",
        )

        df_six = pd.read_csv(os.path.join(DATA_DIR, "six_horizon_distribution_benchmarks.csv"))
        six_headers = [
            "Horizon",
            "Real Std",
            r"$F_4$ Std",
            r"$W_1$ ($F_4$)",
            r"$W_1$ (Exp)",
            r"$W_1$ (GBM)",
            r"$D_{\mathrm{KS}}$ ($F_4$)",
            r"$D_{\mathrm{KS}}$ (Exp)",
            r"$D_{\mathrm{KS}}$ (GBM)",
            r"Hill $\hat{\alpha}$",
        ]
        six_rows = []
        for _, r in df_six.iterrows():
            six_rows.append([
                str(r["Horizon"]),
                f"{r['Real_Std_Pct']:.2f}%",
                f"{r['F4_Std_Pct']:.2f}%",
                f"{r['W1_Raw_F4']*1000:.2f}e-3",
                f"{r['W1_Raw_Exp_Walk']*1000:.2f}e-3",
                f"{r['W1_Raw_GBM']*1000:.2f}e-3",
                f"{r['KS_Stat_Norm_F4']:.4f}",
                f"{r['KS_Stat_Norm_Exp_Walk']:.4f}",
                f"{r['KS_Stat_Norm_GBM']:.4f}",
                f"{r['Hill_Alpha_F4']:.3f}",
            ])
        draw_styled_table(
            ax,
            y_top=0.215,
            height=0.155,
            headers=six_headers,
            rows=six_rows,
            col_widths=[0.10, 0.09, 0.09, 0.11, 0.11, 0.10, 0.10, 0.10, 0.10, 0.10],
            title=r"Table 3: Six-Horizon Distribution Benchmarks ($W_1$ Wasserstein, $D_{\mathrm{KS}}$ Kolmogorov-Smirnov, Hill $\hat{\alpha}_{\mathrm{Hill}}$ vs. $2.732$)",
            font_size=7.0,
        )
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 5: Figure 5 (Algebraic Tails vs Random Walks & Origin of Crossover)
        # =====================================================================
        fig, ax = new_a4_page()
        draw_header_footer(ax, 5, total_pages, "5. Algebraic F4 Tails vs. Random Walks & Theoretical Origin of Crossover")

        embed_plot_image(
            fig,
            y_bottom=0.335,
            height=0.600,
            png_name="fig5_f4_vs_random_walk_tails.png",
            caption=r"Figure 5: Multi-horizon tail collapse, survival $P(|r|>k\sigma) \propto k^{-2.732}$, Lorentzian yield $T_{\mathrm{rel}}(\sqrt{3})=1/4$, and scaling law $x_c(T)=\sqrt{3}\,\sigma(T)$.",
        )

        df_tail = pd.read_csv(os.path.join(DATA_DIR, "tail_exceedance_comparison.csv"))
        tail_headers = ["Horizon", "Threshold", r"Move $|r_T|$", "Real BTC", r"Hard-Set $F_4$", r"Treatise $F_4$", "Exp. Walk", "Gaussian Walk"]
        tail_rows = []
        for _, r in df_tail.iloc[[1, 2, 3, 5, 6, 8, 10, 11, 13]].iterrows():
            tail_rows.append([
                str(r["Horizon"]),
                rf"${r['Threshold_Sigma']:.0f}\,\sigma$",
                f"{r['Move_Pct']:.2f}%",
                f"{r['P_Real_BTC']:.2e}",
                f"{r['P_F4_Sim']:.2e}",
                f"{r['P_Theory_F4_PowerLaw']:.2e}",
                f"{r['P_Exponential_Walk']:.2e}",
                f"{r['P_Gaussian_Random_Walk']:.2e}",
            ])
        draw_styled_table(
            ax,
            y_top=0.290,
            height=0.220,
            headers=tail_headers,
            rows=tail_rows,
            col_widths=[0.10, 0.11, 0.11, 0.13, 0.13, 0.14, 0.14, 0.14],
            title=r"Table 4: Tail Exceedance Probability $P(|r_T| > k\sigma_T)$ — Real BTC & $F_4$ Power Law ($k^{-2.732}$) vs. Random Walks",
            font_size=7.0,
        )
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 6: Figure 6 (Saturation & Comprehensive Self-Correlation Benchmarks)
        # =====================================================================
        fig, ax = new_a4_page()
        draw_header_footer(ax, 6, total_pages, "6. Comprehensive Self-Correlation & Cross-Correlation Benchmarks")

        embed_plot_image(
            fig,
            y_bottom=0.355,
            height=0.580,
            png_name="fig6_saturation_and_comprehensive_correlations.png",
            caption=r"Figure 6: Asymptotic saturation ceiling ($\mathrm{USD}\ 296,992$), $|r_t|$ & $r_t^2$ ACFs, linear & sign ACFs (1–48h), and multi-horizon $D_{\mathrm{KS}}$ benchmark.",
        )

        df_cb = pd.read_csv(os.path.join(DATA_DIR, "comprehensive_correlation_benchmarks.csv"))
        cb_headers = ["Correlation / Self-Correlation Metric", "Real BTC Target", r"Hard-Set $F_4$ Sim", "Exponential Walk", "Gaussian Walk"]
        metric_math_map = {
            "|r_t| Volatility ACF RMSE (1h–90d)": r"$|r_t|$ Volatility ACF RMSE (1h–90d)",
            "|r_t| Volatility ACF Shape Corr R (1h–90d)": r"$|r_t|$ Volatility ACF Shape Corr $R$ (1h–90d)",
            "r_t^2 Squared Return ACF RMSE (1h–90d)": r"$r_t^2$ Squared Return ACF RMSE (1h–90d)",
            "r_t^2 Squared Return ACF Shape Corr R (1h–90d)": r"$r_t^2$ Squared Return ACF Shape Corr $R$ (1h–90d)",
            "Linear Return ACF(r_t, 1h) Microstructure Recoil": r"Linear Return $\mathrm{ACF}(r_t, 1\mathrm{h})$ Microstructure Recoil",
            "Linear Return ACF(r_t, 1–48h) RMSE": r"Linear Return $\mathrm{ACF}(r_t, 1\mathrm{-}48\mathrm{h})$ RMSE",
            "Directional Sign ACF(sign(r_t), 1–48h) RMSE": r"Directional Sign $\mathrm{ACF}(\mathrm{sgn}(r_t), 1\mathrm{-}48\mathrm{h})$ RMSE",
            "Downside Leverage Corr(r_t, r_{t+k}^2) Mean (1–24h)": r"Downside Leverage $\mathrm{Corr}(r_t, r_{t+k}^2)$ Mean (1–24h)",
            "Downside Leverage Corr(r_t, r_{t+k}^2) RMSE (1–48h)": r"Downside Leverage $\mathrm{Corr}(r_t, r_{t+k}^2)$ RMSE (1–48h)",
            "Short-Term Hurst Exponent H (1h–24h)": r"Short-Term Hurst Exponent $H$ (1h–24h)",
            "Medium-Term Hurst Exponent H (1d–30d)": r"Medium-Term Hurst Exponent $H$ (1d–30d)",
            "Macro-Cycle Hurst Exponent H (30d–180d)": r"Macro-Cycle Hurst Exponent $H$ (30d–180d)",
            "Macro Cycle Detuning Corr(delta_Real, delta_Model)": r"Macro Cycle Detuning $\mathrm{Corr}(\delta_{\mathrm{Real}}, \delta_{\mathrm{Model}})$",
        }
        cb_rows = []
        for _, r in df_cb.iterrows():
            m_raw = str(r["Metric"])
            cb_rows.append([
                metric_math_map.get(m_raw, m_raw),
                f"{r['Real_BTC_Target']:.4f}",
                f"{r['F4_Step_Oscillator']:.4f}",
                f"{r['Exponential_Random_Walk']:.4f}",
                f"{r['Gaussian_Random_Walk']:.4f}",
            ])
        draw_styled_table(
            ax,
            y_top=0.312,
            height=0.250,
            headers=cb_headers,
            rows=cb_rows,
            col_widths=[0.44, 0.14, 0.14, 0.14, 0.14],
            title="Table 5: Comprehensive Self-Correlation, Leverage Asymmetry, Hurst & Macro Detuning Benchmarks",
            font_size=6.8,
        )
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 7: Figure 7 (Yearly 2018-2026 & Halving-Epoch Distributions)
        # =====================================================================
        fig, ax = new_a4_page()
        draw_header_footer(ax, 7, total_pages, "7. Yearly (2018–2026) & Halving-Epoch Return Distribution Evolution")

        embed_plot_image(
            fig,
            y_bottom=0.325,
            height=0.610,
            png_name="fig7_yearly_and_epoch_distributions.png",
            caption=r"Figure 7: Calendar-year 1h return distributions (2018–2026), halving-epoch contraction, and universal collapse under $z = r_t / \sigma_{\mathrm{year}}$.",
        )

        df_yr = pd.read_csv(os.path.join(DATA_DIR, "yearly_and_epoch_distributions.csv"))
        yr_headers = [
            "Year",
            "Hours",
            "Real 1h Std",
            r"$F_4$ 1h Std",
            "Real Ann. Vol",
            r"$F_4$ Ann. Vol",
            r"Real $x_c$",
            r"$F_4$ Sim $x_c$",
            r"$W_1$ Dist ($F_4$)",
            r"$D_{\mathrm{KS}}$ ($F_4$)",
        ]
        yr_rows = []
        for _, r in df_yr.iterrows():
            yr_rows.append([
                f"{int(float(r['Period']))}",
                f"{int(r['N_Hours']):,}",
                f"{r['Real_Hourly_Std_Pct']:.2f}%",
                f"{r['F4_Hourly_Std_Pct']:.2f}%",
                f"{r['Real_Annual_Vol_Pct']:.1f}%",
                f"{r['F4_Annual_Vol_Pct']:.1f}%",
                rf"$\pm${r['Crossover_xc_Real_Pct']:.2f}%",
                rf"$\pm${r['Crossover_xc_F4_Pct']:.2f}%",
                f"{r['W1_Dist_F4']*1000:.2f}e-3",
                f"{r['KS_Norm_F4']:.4f}",
            ])
        draw_styled_table(
            ax,
            y_top=0.282,
            height=0.218,
            headers=yr_headers,
            rows=yr_rows,
            col_widths=[0.07, 0.08, 0.10, 0.10, 0.11, 0.11, 0.10, 0.10, 0.12, 0.11],
            title=r"Table 6: Year-by-Year Volatility Contraction, Crossover $x_c(\mathrm{year}) = \sqrt{3}\sigma_{\mathrm{year}}$, and Distribution Fit (2018–2026)",
            font_size=6.9,
        )
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 8: Figure 8 (Statistical Smoothness & Roughness of Price Changes)
        # =====================================================================
        fig, ax = new_a4_page()
        draw_header_footer(ax, 8, total_pages, "8. Statistical Smoothness & Roughness Properties of Price Changes")

        embed_plot_image(
            fig,
            y_bottom=0.335,
            height=0.600,
            png_name="fig8_price_smoothness_and_roughness_metrics.png",
            caption=r"Figure 8: Kaufman Path Efficiency $ER(\tau)$, Multifractal Holder Smoothness $H(q)$, Curvature $\mathcal{R}_2(\tau)$, and Burst Concentration $C_{\max}(\tau)$.",
        )

        df_sm = pd.read_csv(os.path.join(DATA_DIR, "price_smoothness_metrics.csv"))
        sm_headers = [
            "Window",
            r"Real $C_{\max}$",
            r"$F_4$ $C_{\max}$",
            r"GBM $C_{\max}$",
            "Instant Cliff",
            r"Real $ER(\tau)$",
            r"$F_4$ $ER(\tau)$",
            r"Real $\mathcal{R}_2$",
            r"$F_4$ Sim $\mathcal{R}_2$",
        ]
        sm_rows = []
        for _, r in df_sm.iterrows():
            sm_rows.append([
                f"{int(r['Window_Hours'])} Hours",
                f"{r['Burst_Conc_Real_BTC']:.3f}",
                f"{r['Burst_Conc_F4_Sim']:.3f}",
                f"{r['Burst_Conc_GBM_Walk']:.3f}",
                f"{r['Burst_Conc_Instant_Jump']:.3f}",
                f"{r['Path_Efficiency_Real_BTC']:.3f}",
                f"{r['Path_Efficiency_F4_Sim']:.3f}",
                f"{r['Curvature_R2_Real_BTC']:.3f}",
                f"{r['Curvature_R2_F4_Sim']:.3f}",
            ])
        draw_styled_table(
            ax,
            y_top=0.290,
            height=0.185,
            headers=sm_headers,
            rows=sm_rows,
            col_widths=[0.10, 0.11, 0.11, 0.11, 0.13, 0.11, 0.11, 0.11, 0.11],
            title=r"Table 7: Price Smoothness, Path Efficiency $ER(\tau)$, Curvature $\mathcal{R}_2(\tau)$, and Intra-Cascade Burst Concentration $C_{\max}(\tau)$",
            font_size=7.0,
        )
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 9: Complete First-Principles Derivation: Aggregators -> Evolution Eq
        # =====================================================================
        fig, ax = new_a4_page()
        draw_header_footer(
            ax,
            9,
            total_pages,
            "9. First-Principles Derivation: Aggregators to Oscillator",
        )

        draw_formula_box(
            ax,
            y_top=0.935,
            height=0.285,
            title=r"1. From Void & Recursive Operators (292*.tex / Ch. 16) to Multiverse Shell Closures (043*.tex / Ch. 15)",
            title_size=8.1,
            lines=[
                (
                    r"• Stage 1 — Axiom of Void & Recursive Operator Evolution (292*.tex / Ch. 16, Eqs. 16.2–16.18; 262*.tex / Ch. 134, Eq. 134.24):",
                    7.2,
                    0.022,
                ),
                (
                    r"  Global Void balance $\Sigma_{[\lambda]=1}^{D_{n_*}} K[\lambda] = 0$ (Eq. 16.8). Every branch state $S_n^{[\lambda]}$ is a recursion of Reflection $R_j$ ($R_j^2=I$, doubling $D_n=2^n$)",
                    6.95,
                    0.022,
                ),
                (
                    r"  and Eversion $E_j$ ($E_j^4=I$, cycling $\{1, i, -1, -i\}$):   $S_n^{[\lambda]} = E_n(R_n^{b_\lambda(n)}(S_{n-1}^{[\lambda']})) = \Pi_{j=1}^n (E_j \circ R_j^{b_\lambda(j)})(S_0).$",
                    7.0,
                    0.024,
                ),
                (
                    r"• Stage 2 — Multiverse Assembly Map, Three Unfolding Modes & Three Shell Closures (043*.tex / Ch. 15, Thms. 22–26, Fig. 15.1):",
                    7.2,
                    0.021,
                ),
                (
                    r"  Unfolding modes: digital $N(n)=2^n$ ($S=n\ln 2$), analog $r(k)=r_0\alpha^k$ ($D=\frac{\ln 2}{\ln\alpha^{-1}}$), and $F_4$ inter-branch packing $D_{\mathrm{packing}}=\frac{\ln 2}{12}$ (Eq. 15.29),",
                    6.95,
                    0.020,
                ),
                (
                    r"  buckling 2D sheets above $N_{\mathrm{crit}}=2$ into a 3D tetrahedral foam ($3+1\mathrm{D}$). Three conjugate shell closures (Theorem 26):  (i) Shell I ($E^4=I$ at",
                    6.95,
                    0.019,
                ),
                (
                    r"  $n\equiv 0\ (\mathrm{mod}\ 4)$): folds $T^3$ into Archive & reseeds $2^4=16$ roots (Rayleigh-Taylor rebound $\rho_K\to\infty$, Ch. 43 Eq. 43.6);  (ii) Shell II ($2.5\mathrm{D}$",
                    6.95,
                    0.019,
                ),
                (
                    r"  Frustration Membrane at $n=4k+2, d^*=2.5$): $F(d^*)=S_{\mathrm{topo}}-S_{\mathrm{geom}}=0, \; X_{\mathrm{total}}=0$ (Eqs. 15.16, 15.19), where $U/\bar{U}$ grinding stones",
                    6.95,
                    0.019,
                ),
                (
                    r"  collide ($\kappa_U+\kappa_{\bar{U}}=0$, Eq. 15.22);  (iii) Shell III (Global Observer Bubble $N_{\mathrm{obs}}=2^{1/\alpha}\approx 2^{137}$): continuous self-closure $x_*=\alpha^{x_*}\approx 0.2678.$",
                    6.95,
                    0.022,
                ),
                (
                    r"• ALONG vs. ACROSS Projection (043*.tex Cor. 27; 292*.tex Eq. 16.45): Individual paths run ALONG branches $[\lambda]=\mathrm{UTI}$; ticker price $P(t)$ is",
                    7.0,
                    0.019,
                ),
                (
                    r"  an ACROSS semantic projection $\mathcal{O}(\tau) = D_\tau[K(n)] = N_\tau(F_\tau(\{I_r\}))$ slicing column $n$ and erasing $2^n$ individual branch identities $[\lambda].$",
                    6.95,
                    0.020,
                ),
            ],
            bg="#E3F2FD",
            edge="#0277BD",
        )

        draw_formula_box(
            ax,
            y_top=0.634,
            height=0.272,
            title=r"2. From Hierarchical & Complex Aggregators (292*.tex, 265*.tex, 262*.tex) to the Oscillator Evolution Equation",
            title_size=7.9,
            lines=[
                (
                    r"• Stage 3 — Multi-Level Hierarchical Aggregator (292*.tex Eq. 16.19) & Complex Kernel $A(n)$ (265*.tex Eq. 61.22; 298*.tex Eq. 60.19):",
                    6.9,
                    0.022,
                ),
                (
                    r"  $K(n) = K_0\,\Pi_{L=1}^N A_\lambda^{(L)}(n)[|B_k^{(\lambda,L)}(\gamma_L^{w} e^{i\phi}) S_{\mathrm{nested}} + b_\lambda|^{p_L}]$  $\Longrightarrow$  in log-price $x=\ln K(n)$, the outer product $\Pi_L$ over nested shells",
                    6.6,
                    0.021,
                ),
                (
                    r"  $m\in\{92,95,98,101,105\}$ becomes an exact additive sum! Within each shell, the 7 Equivalent Forms (265*.tex Eqs. 61.14–61.24) yield:",
                    6.6,
                    0.021,
                ),
                (
                    r"  $A(n) = \Sigma_{k=1}^n (-1)^{k-1} i^{n-k} \gamma^{n-k/d} + b$   ($\gamma=d=\frac{1}{2}\alpha^{-1/2}\approx 5.8531, \;\; b_{\mathrm{agg}}=\frac{1}{2}\gamma^{-1/d}\approx 0.3697 \leftrightarrow b_{F_4}=\frac{1-x_*}{2}\approx 0.3661$).",
                    6.7,
                    0.022,
                ),
                (
                    r"  Dual-Route Equivalence (298*.tex Fig. 60.2; 292*.tex Eqs. 16.23, 16.36–16.39): Evaluating $A(1), A(2), A(3)$ gives Koide $K_{\mathrm{agg}}=0.66688\approx \frac{2}{3},$",
                    6.6,
                    0.020,
                ),
                (
                    r"  which is algebraically identical to the palindromic $F_4$ Cartan polynomial $P(\mu)=\mu^4-4\mu^2+1=0 \;\Longleftrightarrow\; x + \frac{1}{x} = 4 \;\Longrightarrow\; x_{1,2} = 2\pm\sqrt{3}!$",
                    6.7,
                    0.024,
                ),
                (
                    r"• Stage 4 — How the $4\times 4$ Markov–Eversion Complex Aggregator Generates Our 2nd-Order Oscillator (262*.tex / Ch. 134, Thm. 498):",
                    6.9,
                    0.021,
                ),
                (
                    r"  The 4 phase populations $\mathbf{N}(n)=(N_0,N_1,N_2,N_3)^T$ evolve via $\mathbf{N}(n+1) = [(1-p_0)I_4 + p_0 E^{-1}]\mathbf{N}(n).$ Its complex eigenmode ($m=1$),",
                    6.6,
                    0.021,
                ),
                (
                    r"  $Z(n) = \Sigma_{k=0}^3 i^k N_k(n) = [N_0 - N_2]_{\mathrm{Real\ Detuning\ }\delta_n} + \, i\,[N_1 - N_3]_{\mathrm{Imag\ Flow\ } y_n \propto \Phi^+ - \Phi^-},$  obeys $Z(n+1) = r(p_0)e^{-i\theta(p_0)}Z(n)$ (Eq. 134.46).",
                    6.6,
                    0.022,
                ),
                (
                    r"  Eliminating hidden imaginary flow $y_n = \mathrm{Im}\,Z(n)$ across steps $n-1,n,n+1$ yields the 2nd-order real oscillator $\delta_{n+1} - 2r\cos\theta\,\delta_n + r^2\delta_{n-1} = 0$",
                    6.55,
                    0.020,
                ),
                (
                    r"  with half-cycle damping $r^{n_{1/2}}=b=\frac{1-x_*}{2}$ and pressure-throttled softening $\omega_{\mathrm{eff}}^2(\delta_t) = \omega_{\mathrm{fast}}^2 / (1 + 2(x_2-x_*)\delta_t^2)$ (Eq. 134.40)!",
                    6.6,
                    0.020,
                ),
            ],
            bg="#F3E5F5",
            edge="#6A1B9A",
        )

        ont_headers = [
            "Author's Ontological Statement",
            "Treatise Formalism (043, 292, 265, 262, 054/223*.tex)",
            "Exact Implementation in F4 Simulator",
        ]
        ont_rows = [
            [
                "1. System is blowing foam from a tube\nemitting one bubble at a time",
                r"262*.tex Eq. 134.23 & 043*.tex Cor. 25: 1D tube emits" "\n" r"one $\delta$-cell $S_{n+1}=S_n+\delta(\Phi_n^+-\Phi_n^-)$; $D_{\mathrm{pack}}=\frac{\ln 2}{12}$",
                r"Sequential 1D discrete stepping $t \to t + \delta t$" "\n" r"emitting $(O_t, H_t, L_t, C_t)$ bubbles into Archive",
            ],
            [
                "2. Trajectories inside the foam",
                r"043*.tex Fig. 15.1 & Cor. 27; 292*.tex Eq. 16.2: Paths" "\n" r"run ALONG edges $[\lambda]=\mathrm{UTI}$ across $2.5\mathrm{D}$ Shell II",
                r"Order-flow cascades propagating across shared" "\n" r"liquidity membranes when $|u_t| > \sqrt{3}\,\sigma_t$",
            ],
            [
                "3 & 4. Market foam at different scales is\ncandlesticks; blowing candles of all calibers",
                r"292*.tex Eq. 16.19 & 223*.tex Thm. 781(iii): $\Pi_L A^{(L)}$" "\n" r"blows quadrupole ($l=2$, 4-pole) candles at all $m$",
                r"4-rung Proton-Compton cascade ($m=92..101$) in" "\n" r"$m=105$ halving + aggregate_candlestick_foam()",
            ],
            [
                "5. The Universe Bubble is the complete\nframe from start to end of the market",
                r"043*.tex Thm. 26 Shell III ($N_{\mathrm{obs}}=2^{1/\alpha}\approx 2^{137}$)" "\n" r"& 292*.tex Eq. 16.21 ($x_*=\alpha^{x_*}$): global horizon",
                r"Full frame from $P_{\mathrm{base}}$ (USD 650) to finite" "\n" r"saturation ceiling $P_{\mathrm{eq}}^{(\infty)} = \mathrm{USD}\ 296,992$",
            ],
            [
                "6. Coherent groups form attractors:\nvarious shelves, walls, supports",
                r"043*.tex Shell II ($X_{\mathrm{total}}=0$), 292*.tex $x+1/x=4$," "\n" r"& 223*.tex Thm. 783: phase-locked triage attractors",
                r"Shelves: $P_{\mathrm{eq}}^{(k)}$; Walls: $\pm 9.39\%, \; z_c=\sqrt{3}$;" "\n" r"Supports: $x_*=26.8\%, \; b=36.6\%, \; 1-b=63.4\%$",
            ],
            [
                "7. Formation/decay trajectories invisible;\nprice is a flattened projection of all mixed",
                r"043*.tex Cor. 27, 292*.tex Eq. 16.45 & 262*.tex Thm. 498:" "\n" r"ACROSS $D_\tau[K(n)]$ projects onto $\mathrm{Re}\,Z_n$, erasing $[\lambda]$",
                r"1D log-price $x_t = \mathrm{Re}\,Z_t$ mixing all shells;" "\n" r"cancelled 5D ALONG excursions kept in wicks",
            ],
        ]
        draw_styled_table(
            ax,
            y_top=0.336,
            height=0.280,
            headers=ont_headers,
            rows=ont_rows,
            col_widths=[0.29, 0.37, 0.34],
            title="Table 8: Synthesis of the Multi-Scale Candlestick Foam, Aggregators & Market Multiverse (043, 292, 265, 262, 054/223*.tex)",
            font_size=6.25,
            title_size=7.4,
        )
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 10: How Ontology Forms the Simulator, Figure 9 & Table 9 (OHLC Foam)
        # =====================================================================
        fig, ax = new_a4_page()
        draw_header_footer(
            ax,
            10,
            total_pages,
            "10. Complex Aggregator Equivalence & Candlestick Foam Verification",
        )

        draw_formula_box(
            ax,
            y_top=0.935,
            height=0.145,
            title=r"3. Why No More Complex Aggregators Are Needed & How Oological Candlesticks ($l=2, \; 2^2=4$ Poles) Are Synthesized",
            title_size=7.6,
            lines=[
                (
                    r"• Dual-Route & Markov-Eversion Equivalence (298*.tex Ch. 60, 292*.tex Eq. 16.23, 262*.tex Thm. 498): Evaluating the complex kernel $A(n)$ gives",
                    6.65,
                    0.020,
                ),
                (
                    r"  $K_{\mathrm{agg}}=0.66688\approx 2/3 \Longleftrightarrow x+1/x=4$ ($x_2=2+\sqrt{3}$), and projecting the 1st-order complex aggregator $Z_{n+1}=r e^{-i\theta}Z_n$ onto $\delta_n=\mathrm{Re}\,Z_n=N_0-N_2$",
                    6.65,
                    0.021,
                ),
                (
                    r"  reproduces our 2nd-order real oscillator to machine precision ($1.8\times 10^{-13}$, Fig. 9A). Thus no extra complex aggregator is needed!",
                    6.65,
                    0.021,
                ),
                (
                    r"• 4-Pole Oological Candlestick Foam (223*.tex Thm. 781(iii) $l=2$, 262*.tex Eq. 134.23): Body $\Delta x_t = \ln(C_t/O_t) = \Phi_t^+ - \Phi_t^-$ & range $\ln(H_t/L_t) = \Phi_t^+ + \Phi_t^-$",
                    6.55,
                    0.020,
                ),
                (
                    r"  give flow divergence $D_{\mathrm{candle}}(T) = \frac{|\Phi_T^+ - \Phi_T^-|}{\Phi_T^+ + \Phi_T^-} = \frac{|\ln(C_T/O_T)|}{\ln(H_T/L_T)} \longrightarrow \omega_{\mathrm{cross}}(b,1-b) = \frac{1}{2}$ (Eq. 187.7, verified across 1h–1mo with RMSE = 0.0232).",
                    6.65,
                    0.020,
                ),
            ],
            bg="#E8F5E9",
            edge="#2E7D32",
        )

        embed_plot_image(
            fig,
            y_bottom=0.258,
            height=0.515,
            png_name="fig9_ontological_eversion_foam_and_multiverse.png",
            caption=r"Figure 9: (A) Complex Aggregator $Z_{n+1}=r e^{-i\theta}Z_n$ vs 2nd-order oscillator, (B) 1h/1d/6d candles, (C) shelves/walls/supports, (D) OHLC verification.",
            caption_size=6.85,
        )

        df_foam = pd.read_csv(os.path.join(DATA_DIR, "ontological_candlestick_foam_metrics.csv"))
        foam_headers = [
            "Caliber",
            "Hours",
            "Real Range",
            r"$F_4$ Sim Range",
            r"Real Body/Range $D$",
            r"$F_4$ Body/Range $D$",
            r"Real 5D Wick ($1-D$)",
            r"$F_4$ 5D Wick ($1-D$)",
        ]
        foam_rows = []
        for _, r in df_foam.iterrows():
            foam_rows.append([
                str(r["Caliber"]),
                f"{int(r['Hours'])}h",
                f"{r['Real_Mean_Range_Pct']:.2f}%",
                f"{r['F4_Mean_Range_Pct']:.2f}%",
                f"{r['Real_Body_to_Range_D']:.4f}",
                f"{r['F4_Body_to_Range_D']:.4f}",
                f"{r['Real_Wick_Share']:.4f}",
                f"{r['F4_Wick_Share']:.4f}",
            ])
        draw_styled_table(
            ax,
            y_top=0.218,
            height=0.160,
            headers=foam_headers,
            rows=foam_rows,
            col_widths=[0.13, 0.08, 0.12, 0.12, 0.14, 0.14, 0.14, 0.13],
            title=r"Table 9: Multi-Caliber Candlestick Foam Verification (1h to 1mo, Flow Divergence $D = |\ln(C/O)|/\ln(H/L)$, RMSE = 0.0232)",
            font_size=6.8,
            title_size=7.6,
        )
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 11: 20-Sample Trajectory Ensembles (1d, 1w, 1mo, 2017-2026) & Corridors
        # =====================================================================
        fig, ax = new_a4_page()
        draw_header_footer(
            ax,
            11,
            total_pages,
            "11. Multi-Sample Trajectory Ensembles & Treatise Corridors",
        )

        draw_formula_box(
            ax,
            y_top=0.935,
            height=0.172,
            title=r"4. Can the Treatise Define a Corridor Where Everything Will Be? — Three-Tier Nested Topological Corridor Hierarchy",
            title_size=7.3,
            lines=[
                (
                    r"• Tier 1 — Inner Elastic Yield Corridor (054*.tex Thm. 763(i) Eq. 186.2 & Thm. 774(ii) Eq. 186.44): At horizon $\tau$ ($1\mathrm{d}, 1\mathrm{w}, 1\mathrm{mo}$), the elastic core",
                    6.6,
                    0.019,
                ),
                (
                    r"  is $\mathcal{C}_{\mathrm{elastic}}(\tau) = [\hat{x} - \sqrt{3}\sigma_{\mathrm{eff}}(\tau), \; \hat{x} + \sqrt{3}\sigma_{\mathrm{eff}}(\tau)]$ ($z_c=\sqrt{3}\approx 1.732$, where $T_{\mathrm{rel}}(\sqrt{3}) = \frac{1}{1+3} = \frac{1}{4} = \frac{1}{\mathrm{rank}(F_4)}$), and $\pm\Delta\rho_{1/2} = \pm 9.39\%$ around $P_{\mathrm{osc}}(t).$",
                    6.6,
                    0.019,
                ),
                (
                    r"  Because $|z|>\sqrt{3}$ yields into a power-law cascade $P(|r|>k\sigma)\propto k^{-(1+\sqrt{3})}$, Tier 1 is a soft/permeable core containing $94.7\%\mathrm{-}99.4\%$ of short paths.",
                    6.6,
                    0.020,
                ),
                (
                    r"• Tier 2 — Outer Spatial Expansion / Cascade Corridor ($x_2 = 2+\sqrt{3} \approx 3.732$, 292*.tex Eq. 16.23 & 054*.tex Thm. 770): Single-shell spatial ceiling",
                    6.6,
                    0.019,
                ),
                (
                    r"  $\mathcal{C}_{\mathrm{cascade}}(\tau) = [\hat{x} - \frac{14}{13}x_2\sigma_{\mathrm{eff}}(\tau), \; \hat{x} + x_2\sigma_{\mathrm{eff}}(\tau)]$ ($100.0\%$ containment on 1d/1w/1mo) & macro $P_{\mathrm{osc}}(t)e^{\pm x_2\Delta\rho_{1/2}}$ ($\pm 35.05\%$, cubic wall $b\kappa e_t^2$).",
                    6.6,
                    0.020,
                ),
                (
                    r"• Tier 3 — Hard Macro Epoch Triage & Saturation Envelope (043*.tex Thm. 26, 292*.tex Eq. 16.21, 223*.tex Thm. 783): Bounded below by",
                    6.6,
                    0.019,
                ),
                (
                    r"  self-closure floor $x_*=26.78\%$ and above by $x_{\mathrm{eq}}^{(k)}+(1-x_*)\Delta x_k$ and $P_{\mathrm{eq}}^{(\infty)} \approx \mathrm{USD}\ 296,992$ ($100.0\%$ of Real BTC & $99.75\%$ of 20-sample 9yr ensemble!).",
                    6.6,
                    0.019,
                ),
            ],
            bg="#FFF8E1",
            edge="#E65100",
        )

        embed_plot_image(
            fig,
            y_bottom=0.232,
            height=0.515,
            png_name="fig10_multi_sample_trajectories_and_corridors.png",
            caption=r"Figure 10: 20 $F_4$ sample trajectories over the same calendar time vs Real BTCUSDT & Treatise Corridors: (A) 1 Day, (B) 1 Week, (C) 1 Month, (D) 2017–2026.",
            caption_size=6.85,
        )

        df_cor = pd.read_csv(os.path.join(DATA_DIR, "trajectory_corridor_coverage_metrics.csv"))
        cor_headers = [
            "Calendar Horizon",
            "Hours",
            "Inner Corridor (Tier 1)",
            "Outer Corridor (Tier 2 / Tier 3)",
            "Real In",
            "20-Sim In",
            "Real Out",
            "20-Sim Out",
        ]
        cor_rows = []
        for idx_c, r in df_cor.iterrows():
            h_short = str(r["Horizon"]).split(" (")[0]
            if idx_c < 3:
                in_form = r"$\pm\sqrt{3}\,\sigma_{\mathrm{eff}}(\tau)\;\;(\pm 1.732\,\sigma)$"
                out_form = r"$[-\frac{14}{13}x_2\sigma_{\mathrm{eff}}(\tau),\; +x_2\sigma_{\mathrm{eff}}(\tau)]\;\;(x_2=2+\sqrt{3})$"
            else:
                in_form = r"$P_{\mathrm{osc}}(t)\,\exp(\pm x_2\Delta\rho_{1/2})\;\;(\pm 35.05\%\ \mathrm{log})$"
                out_form = r"$[x_{\mathrm{eq}}^{(k)} - (1-x_*)\Delta x_k,\; x_{\mathrm{eq}}^{(k)} + (1-x_*)\Delta x_k]$"
            cor_rows.append([
                h_short,
                f"{int(r['Hours']):,}h",
                in_form,
                out_form,
                f"{r['Real_BTC_In_Inner_Elastic_Pct']:.2f}%",
                f"{r['F4_20Samples_In_Inner_Elastic_Pct']:.2f}%",
                f"{r['Real_BTC_In_Outer_Cascade_Pct']:.2f}%",
                f"{r['F4_20Samples_In_Outer_Cascade_Pct']:.2f}%",
            ])
        draw_styled_table(
            ax,
            y_top=0.192,
            height=0.132,
            headers=cor_headers,
            rows=cor_rows,
            col_widths=[0.13, 0.08, 0.22, 0.25, 0.08, 0.08, 0.08, 0.08],
            title="Table 10: Treatise Three-Tier Corridor Containment Across 1 Day, 1 Week, 1 Month, and Full 9-Year History (2017–2026)",
            font_size=6.3,
            title_size=7.4,
        )
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 12: 40-Path Multi-Timescale Verification (1h to 1mo) & Yearly Envelope
        # =====================================================================
        fig, ax = new_a4_page()
        draw_header_footer(
            ax,
            12,
            total_pages,
            "12. 40-Path Multi-Timescale Verification (1h to 1mo) & Yearly Envelope",
        )

        draw_formula_box(
            ax,
            y_top=0.935,
            height=0.130,
            title=r"Orthogonal $F_4$ 24-Short-Root / 24-Long-Root Decomposition & Continuous $2^{-t/T_H}$ Halving Volatility Contraction",
            title_size=7.6,
            lines=[
                (
                    r"• 24 Long Roots (16d, 91d) $\to$ Log-Normal Macro Weather $V_{\mathrm{long}}(t) = \exp(2b g_{\mathrm{long}} - 2b^2)$ ($\sigma_{\mathrm{long}} = b = \frac{1-x_*}{2} \approx 0.3661$, finite moments).",
                    6.45,
                    0.021,
                ),
                (
                    r"• 24 Short Roots (1h, 4h, 36h) $\to$ Bounded Inverse-Gamma($\nu/2$) Cavities $V_{\mathrm{short}}(t)$ via unit partition $\frac{1}{2} + b + \frac{x_*}{2} \equiv 1$, capped at $z_c^2 = 3.0$.",
                    6.45,
                    0.021,
                ),
                (
                    r"• Continuous Halving Contraction: $\sigma_{\mathrm{base}}(t) = \sigma_0 [x_* + (1 - x_*)\,2^{-t/T_H}]$ removes epoch-boundary jumps and matches all 9 years (2018–2026).",
                    6.45,
                    0.021,
                ),
                (
                    r"• 40-Path Result (1h–1mo): Real BTC sits inside F4's 10–90% envelope for volatility sd, kurtosis cascade, and every calendar year 2018–2026.",
                    6.45,
                    0.021,
                ),
            ],
            bg="#E3F2FD",
            edge="#0277BD",
        )

        ms_full_headers = [
            "Horizon",
            "sd Real vs F4\n[10%, 90%]",
            "p3 (>3s)\nReal / F4",
            "p5 (>5s)\nReal / F4",
            "q999 (s)\nReal / F4",
            "Kurtosis Real vs F4\n[10%, 90%]",
            "acf1(|r|)\nReal / F4",
        ]
        ms_full_rows = [
            ["1h", "0.76% vs 0.72% [0.63,0.80]", "1.94% / 1.88%", "0.477% / 0.473%", "8.31 / 7.92", "37.1 vs 24.4 [19.9,39.1]", "0.317 / 0.278"],
            ["4h", "1.45% vs 1.41% [1.27,1.59]", "1.98% / 1.86%", "0.402% / 0.373%", "7.21 / 6.97", "21.2 vs 14.5 [10.7,21.7]", "0.265 / 0.280"],
            ["12h", "2.44% vs 2.43% [2.19,2.72]", "1.95% / 1.77%", "0.249% / 0.309%", "6.00 / 6.50", "9.5 vs 9.9 [6.8,15.4]", "0.281 / 0.247"],
            ["1d", "3.52% vs 3.44% [3.08,3.83]", "1.79% / 1.69%", "0.237% / 0.259%", "6.06 / 6.20", "9.7 vs 7.2 [4.8,12.1]", "0.216 / 0.236"],
            ["3d", "5.99% vs 6.00% [5.37,6.68]", "1.50% / 1.52%", "0.149% / 0.184%", "5.57 / 5.70", "4.3 vs 4.6 [2.8,9.7]", "0.235 / 0.206"],
            ["1w", "9.31% vs 9.27% [8.38,10.7]", "1.39% / 1.33%", "0.147% / 0.122%", "5.34 / 5.17", "3.4 vs 3.2 [1.6,5.8]", "0.118 / 0.203"],
            ["1mo", "20.5% vs 20.6% [18.6,23.4]", "1.15% / 1.07%", "0.006% / 0.000%", "4.37 / 4.25", "1.6 vs 1.6 [0.4,3.8]", "0.010 / 0.170"],
        ]
        draw_styled_table(
            ax,
            y_top=0.768,
            height=0.200,
            headers=ms_full_headers,
            rows=ms_full_rows,
            col_widths=[0.07, 0.23, 0.13, 0.14, 0.11, 0.20, 0.12],
            title="Table 11A: 40-Path Multi-Timescale Verification — Full 2017–2026 History (1h to 1mo)",
            font_size=6.3,
            title_size=7.4,
        )

        ms_2y_headers = [
            "Horizon",
            "Real\nsd",
            "F4 Slice sd\n[10%, 90%]",
            "F4 Cont. sd\n[10%, 90%]",
            "p3 Real vs\nSlice / Cont",
            "q999 Real vs\nSlice / Cont",
            "Kurt Real vs\nSlice / Cont",
        ]
        ms_2y_rows = [
            ["1h", "0.48%", "0.48% [0.43%, 0.57%]", "0.47% [0.40%, 0.52%]", "1.90% vs 1.88 / 1.86%", "6.61 vs 7.35 / 7.40", "10.5 vs 15.3 / 14.9"],
            ["4h", "0.94%", "0.95% [0.87%, 1.14%]", "0.93% [0.79%, 1.03%]", "1.89% vs 1.79 / 1.75%", "5.88 vs 6.29 / 6.32", "6.7 vs 8.3 / 8.7"],
            ["12h", "1.61%", "1.64% [1.50%, 2.00%]", "1.60% [1.36%, 1.75%]", "1.72% vs 1.60 / 1.54%", "5.05 vs 5.81 / 5.62", "4.0 vs 5.2 / 4.8"],
            ["1d", "2.26%", "2.30% [2.11%, 2.83%]", "2.23% [1.90%, 2.47%]", "1.67% vs 1.45 / 1.43%", "4.68 vs 5.49 / 5.18", "2.9 vs 4.3 / 3.6"],
            ["3d", "3.85%", "4.08% [3.62%, 5.10%]", "3.92% [3.33%, 4.40%]", "1.26% vs 1.21 / 1.15%", "4.95 vs 4.77 / 4.29", "2.5 vs 2.4 / 1.8"],
            ["1w", "5.90%", "6.38% [5.43%, 7.85%]", "6.13% [5.01%, 6.95%]", "1.84% vs 0.98 / 0.76%", "4.30 vs 3.97 / 3.96", "2.2 vs 1.2 / 0.8"],
        ]
        draw_styled_table(
            ax,
            y_top=0.534,
            height=0.180,
            headers=ms_2y_headers,
            rows=ms_2y_rows,
            col_widths=[0.07, 0.08, 0.19, 0.19, 0.17, 0.15, 0.15],
            title="Table 11B: 40-Path Verification — Recent 2024–2026 Two-Year Regime (Slices & Continuations)",
            font_size=6.3,
            title_size=7.4,
        )

        yr40_headers = [
            "Year",
            "Real\nAnn. Vol",
            "40-Path F4 Median\n[10%, 90%]",
            "Med. 30d Vol\nReal / F4",
            "Kurtosis\nReal / F4",
            "1h >5%\nReal / F4",
            "Max 1h\nReal / F4",
            "In\nBand?",
        ]
        yr40_rows = [
            ["2018", "97%", "92% [75%, 114%]", "67% / 85%", "17 / 18", "50 / 34", "10.9% / 11.9%", "Yes"],
            ["2019", "66%", "62% [51%, 75%]", "60% / 55%", "29 / 18", "16 / 7", "9.4% / 8.0%", "Yes"],
            ["2020", "75%", "66% [54%, 84%]", "52% / 62%", "128 / 18", "18 / 12", "20.1% / 8.7%", "Yes"],
            ["2021", "86%", "68% [57%, 87%]", "71% / 59%", "14 / 18", "16 / 12", "11.6% / 8.7%", "Yes"],
            ["2022", "64%", "66% [48%, 75%]", "65% / 59%", "14 / 17", "6 / 9", "7.2% / 8.0%", "Yes"],
            ["2023", "43%", "48% [37%, 58%]", "40% / 44%", "29 / 17", "5 / 2", "6.4% / 6.2%", "Yes"],
            ["2024", "53%", "49% [37%, 58%]", "50% / 46%", "11 / 18", "0 / 1", "4.7% / 6.3%", "Yes"],
            ["2025", "44%", "47% [40%, 55%]", "40% / 43%", "15 / 19", "1 / 2", "5.0% / 6.0%", "Yes"],
            ["2026", "42%", "44% [34%, 54%]", "40% / 41%", "13 / 16", "0 / 1", "4.9% / 5.4%", "Yes"],
        ]
        draw_styled_table(
            ax,
            y_top=0.318,
            height=0.250,
            headers=yr40_headers,
            rows=yr40_rows,
            col_widths=[0.07, 0.11, 0.22, 0.15, 0.12, 0.11, 0.14, 0.08],
            title="Table 11C: All 9 Calendar Years (2018–2026) — Real BTCUSDT vs. 40-Path F4 10–90% Envelope (9/9 Covered)",
            font_size=6.4,
            title_size=7.4,
        )
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 13: Non-Strawman Baselines (GJR-GARCH-t, 2F-SV-t), Calendar Clock & Frozen ETH
        # =====================================================================
        fig, ax = new_a4_page()
        draw_header_footer(
            ax,
            13,
            total_pages,
            "13. Non-Strawman Baselines, Calendar Modulation & Frozen ETH Test",
        )

        draw_formula_box(
            ax,
            y_top=0.935,
            height=0.162,
            title="Methodological Audit: Non-Strawman Baselines (Fit 2017–2022), Natural 24h/168h Clock & Frozen Cross-Asset Test",
            title_size=7.4,
            lines=[
                (
                    r"• Standard MLE GJR-GARCH(1,1)-t ($\alpha=0.052,\gamma=0.064,\beta=0.915,\nu=3.28$) hits near-IGARCH persistence ($0.9990$) and blows up multi-hour",
                    6.35,
                    0.019,
                ),
                (
                    r"  tails ($1\mathrm{h}$ kurt $102.5$, $1\mathrm{d}$ kurt $40.8$ vs. Real $3.6$; $\mathrm{ACF}$ RMSE $0.1045$) — disproving that any fat-tailed clustered-vol model suffices.",
                    6.35,
                    0.020,
                ),
                (
                    r"• 2-Factor Log-Normal SV-t ($\tau=24\mathrm{h}, 30\mathrm{d}$) avoids blowup, while F4's bounded short-root IG + log-normal slow split tracks 1h–1mo kurtosis",
                    6.35,
                    0.019,
                ),
                (
                    r"  & 90d $\mathrm{ACF}(|r|)$ tighter (RMSE $0.0371$ vs. $0.0775$). Frozen on untouched ETHUSDT-1h ($\sigma_0\times 1.244$ only): $\mathrm{ACF}\ R=0.9798$, $C_{\max}$ RMSE $=0.0130$.",
                    6.35,
                    0.020,
                ),
                (
                    r"• Caveats & 24h/168h Clock: F4's structure was refined on 2017–2026 BTC; the USD 297k ceiling rests on 2.5 cycles. Optional 24h/168h calendar",
                    6.35,
                    0.019,
                ),
                (
                    r"  modulation ($m=94,97$ subordinated time) fits the treatise without breaking tail/variance laws, but F4 is kept frozen as its strength shifts unpredictably.",
                    6.35,
                    0.019,
                ),
            ],
            bg="#FFF8E1",
            edge="#E65100",
        )

        bl_headers = [
            "Horizon\n(2023–26)",
            "Real BTC\np3 / q999 / kurt",
            "F4 Simulator\np3 / q999 / kurt",
            "GJR-GARCH-t\np3 / q999 / kurt",
            "2F-SV-t (24h,30d)\np3 / q999 / kurt",
            "2F-SV-t + Season\np3 / q999 / kurt",
        ]
        bl_rows = [
            ["1h", "1.95% / 7.27 / 13.2", "1.86% / 7.41 / 16.8", "1.59% / 10.01 / 102.5", "1.88% / 7.59 / 23.5", "1.87% / 7.68 / 24.4"],
            ["4h", "1.96% / 6.31 /  8.0", "1.78% / 6.35 /  8.2", "1.57% /  9.42 /  57.9", "1.85% / 6.98 / 15.1", "1.83% / 7.09 / 15.1"],
            ["12h", "1.80% / 5.39 /  4.8", "1.60% / 5.73 /  5.0", "1.58% /  9.36 /  42.2", "1.83% / 6.50 /  9.1", "1.80% / 6.72 /  9.9"],
            ["1d", "1.69% / 4.98 /  3.6", "1.41% / 5.35 /  3.8", "1.58% /  9.94 /  40.8", "1.78% / 6.34 /  7.7", "1.77% / 6.43 /  8.1"],
            ["3d", "1.21% / 4.79 /  2.7", "1.16% / 4.56 /  2.2", "1.57% /  8.76 /  23.0", "1.74% / 5.66 /  4.9", "1.70% / 5.79 /  5.1"],
            ["1w", "1.47% / 4.49 /  1.9", "1.02% / 4.12 /  1.4", "1.54% /  7.96 /  15.3", "1.71% / 5.02 /  3.8", "1.67% / 5.11 /  3.9"],
            ["1mo", "0.23% / 3.09 /  0.4", "0.60% / 3.37 /  0.5", "1.96% /  4.57 /   3.2", "1.33% / 3.98 /  1.8", "1.30% / 3.88 /  1.5"],
            ["ACF / Cmax", "Target (1h..90d)", "RMSE 0.0371 / 0.0260", "RMSE 0.1045 / 0.0265", "RMSE 0.0790 / 0.0300", "RMSE 0.0775 / 0.0270"],
        ]
        draw_styled_table(
            ax,
            y_top=0.738,
            height=0.222,
            headers=bl_headers,
            rows=bl_rows,
            col_widths=[0.10, 0.17, 0.17, 0.19, 0.185, 0.185],
            title="Table 12A: BTC 2023–2026 Head-to-Head vs. Non-Strawman Baselines (40 Paths; GARCH & 2F-SV Fit on 2017–2022)",
            font_size=6.1,
            title_size=7.2,
        )

        eth_headers = [
            "Horizon\n(ETH)",
            "sd F4 [10%, 90%]\nvs. Real ETH",
            "p3 (>3s)\nF4 / ETH",
            "p5 (>5s)\nF4 / ETH",
            "q999 (s)\nF4 / ETH",
            "Kurtosis F4 [10%, 90%]\nvs. Real ETH",
            "acf1(|r|)\nF4 / ETH",
        ]
        eth_rows = [
            ["1h", "0.89% [0.82,1.04] vs 0.95%", "1.89% / 1.87%", "0.475% / 0.423%", "7.99 / 7.83", "25.3 [19.9,36.2] vs 28.4", "0.278 / 0.305"],
            ["4h", "1.74% [1.61,2.01] vs 1.82%", "1.88% / 1.93%", "0.384% / 0.353%", "6.98 / 6.85", "13.0 [10.3,22.4] vs 14.4", "0.287 / 0.250"],
            ["12h", "2.99% [2.77,3.45] vs 3.10%", "1.78% / 1.77%", "0.300% / 0.249%", "6.49 / 6.02", " 9.5 [ 6.4,14.1] vs  7.5", "0.247 / 0.253"],
            ["1d", "4.24% [3.89,4.87] vs 4.48%", "1.70% / 1.67%", "0.262% / 0.202%", "6.14 / 5.83", " 7.5 [ 4.5,11.2] vs  7.1", "0.228 / 0.234"],
            ["3d", "7.32% [6.67,8.30] vs 7.70%", "1.61% / 1.40%", "0.176% / 0.145%", "5.51 / 5.42", " 4.9 [ 3.0, 7.9] vs  3.6", "0.232 / 0.215"],
            ["1w", "11.2% [10.4,12.8] vs 12.1%", "1.43% / 1.58%", "0.122% / 0.104%", "5.12 / 5.01", " 3.2 [ 2.0, 5.8] vs  3.1", "0.205 / 0.077"],
            ["1mo", "24.4% [21.7,26.6] vs 26.7%", "0.96% / 0.76%", "0.000% / 0.000%", "4.16 / 3.51", " 1.3 [ 0.5, 3.2] vs  0.7", "0.124 / 0.082"],
        ]
        draw_styled_table(
            ax,
            y_top=0.486,
            height=0.202,
            headers=eth_headers,
            rows=eth_rows,
            col_widths=[0.08, 0.23, 0.13, 0.14, 0.11, 0.20, 0.11],
            title="Table 12B: Frozen Cross-Asset Generalization — ETHUSDT-1h (2017–2026, Zero Tuning; ACF R=0.9798, C_max RMSE=0.0130)",
            font_size=6.1,
            title_size=7.1,
        )

        cal_headers = [
            "BTCUSDT Regime",
            "Diurnal (24h UTC)\nPeak / Trough MAD",
            "Weekly (168h)\nWkday / Wkend MAD",
            "Day-of-Week MAD\n(Mon..Fri | Sat Sun)",
            "ACF(|r|) Spike\nlag 24h / lag 168h",
        ]
        cal_rows = [
            ["Full 2017–2026 (80,707h)", "1.60x (14:00 vs 05:00)", "1.33x (1.08 vs 0.81)", "1.08 1.06 1.08 1.07 1.09 | 0.76 0.86", "+0.0171 / +0.0116"],
            ["Pre-ETF 2017–2023", "1.45x (14:00 vs 05:00)", "1.24x (1.06 vs 0.85)", "1.05 1.04 1.07 1.06 1.08 | 0.81 0.89", "+0.0124 / +0.0010"],
            ["ETF Era 2024–2026", "2.16x (14:00 vs 10:00)", "1.70x (1.13 vs 0.67)", "1.20 1.13 1.11 1.09 1.13 | 0.58 0.76", "+0.0546 / +0.0935"],
        ]
        draw_styled_table(
            ax,
            y_top=0.244,
            height=0.140,
            headers=cal_headers,
            rows=cal_rows,
            col_widths=[0.20, 0.19, 0.18, 0.27, 0.16],
            title="Table 12C: Natural 24h/168h Calendar Modulation in BTCUSDT (Compatible via Subordinated Time; Unhardcoded in Frozen F4)",
            font_size=6.2,
            title_size=6.9,
        )
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 14: Quantitative Signed vs. Squared ACF & Post-Shock Bunching (Fig. 11)
        # =====================================================================
        fig, ax = new_a4_page()
        draw_header_footer(
            ax,
            14,
            total_pages,
            "14. Signed vs. Squared Return Clustering & Post-Shock Bunching",
        )

        draw_formula_box(
            ax,
            y_top=0.935,
            height=0.148,
            title="Treatise Consistency of Volatility Clustering, Immediate Post-Shock Local Chamber & Live Check (81,727h)",
            title_size=7.2,
            lines=[
                (
                    r"• Clustering vs. Choppiness (v15): Signed $\mathrm{ACF}(r_t, 1\mathrm{h})=-0.023$ (Real $-0.041$, $\mathrm{RMSE}=0.0109$); $\mathrm{ACF}(|r_t|)$ $\mathrm{RMSE}=0.0128$ ($R=0.984$, 4.3x tighter!).",
                    5.65,
                    0.019,
                ),
                (
                    r"• Multi-Scale Weather & Local Cartan Chamber: Bounded $\sqrt{3}$-saturated $16\mathrm{d}/30\mathrm{d}/91\mathrm{d}$ Log-Normal weather + $x_*$ post-shock restoring pull ($q_{\mathrm{run}}=0.11$)",
                    5.85,
                    0.019,
                ),
                (
                    r"  lifts within-year $\mathrm{ACF}(|r|, 24\mathrm{h}/1\mathrm{w})$ from $0.055/0.022 \to 0.132/0.084$ ($0/10, 1/10$ outliers vs $9/10, 7/10$) and $24\text{--}26$ $24\mathrm{h}$ to $0.153$ (Real $0.156$).",
                    5.55,
                    0.020,
                ),
                (
                    r"• Post-Shock Choppiness (40 Paths, v15 ON/ON): 9y 4h-shock VR $6\mathrm{h}/24\mathrm{h}/72\mathrm{h}/1\mathrm{w}=0.90/0.82/0.74/0.81$ (Real $0.78/0.77/0.69/0.79$; $24\text{--}26$ $1\mathrm{w}$ $0.861$ vs $0.866$).",
                    5.15,
                    0.020,
                ),
                (
                    r"• Full-Horizon Scaling (1h to 1mo): Within-yr VR $6\mathrm{h}/24\mathrm{h}/72\mathrm{h}/1\mathrm{w} = 0.96/0.91/0.93/0.93$ (Real $0.92/0.94/0.92/0.93$); 1h Hill $\hat{\alpha}=2.599$ (Real $2.588$).",
                    5.15,
                    0.019,
                ),
            ],
            bg="#E8F5E9",
            edge="#2E7D32",
        )

        embed_plot_image(
            fig,
            y_bottom=0.278,
            height=0.490,
            png_name="fig11_signed_vs_squared_acf_and_bunching.png",
            caption=r"Figure 11: 40-path clustering & choppiness audit (Real BTC 2017–2026-12 vs. F4): (A) Signed $\mathrm{ACF}(r_t)$, (B) $\mathrm{ACF}(r_t^2)$, (C) $\mathrm{ACF}(|r_t|)$, (D) Post-shock bunching.",
            caption_size=6.5,
        )

        acf_df = pd.read_csv(os.path.join(DATA_DIR, "signed_vs_squared_acf_40path.csv"))
        bn_df = pd.read_csv(os.path.join(DATA_DIR, "post_shock_bunching_40path.csv"))
        acf_by_lag = acf_df.set_index("Lag_Hours")
        bn_by_h = bn_df.set_index("Next_Hours")

        sq_rmse = float(np.sqrt(np.mean((acf_df["Real_Sq_ACF"] - acf_df["F4_Sq_Med"]) ** 2)))
        sq_r = float(np.corrcoef(acf_df["Real_Sq_ACF"], acf_df["F4_Sq_Med"])[0, 1])
        abs_rmse = float(np.sqrt(np.mean((acf_df["Real_Abs_ACF"] - acf_df["F4_Abs_Med"]) ** 2)))
        abs_r = float(np.corrcoef(acf_df["Real_Abs_ACF"], acf_df["F4_Abs_Med"])[0, 1])

        def _fmt_acf(lag: int, prefix: str) -> str:
            r = acf_by_lag.loc[lag]
            return f"{r[f'Real_{prefix}_ACF']:+.3f} / {r[f'F4_{prefix}_Med']:+.3f} [{r[f'F4_{prefix}_P10']:+.2f},{r[f'F4_{prefix}_P90']:+.2f}]"

        def _fmt_bn(h: int, kind: str) -> str:
            r = bn_by_h.loc[h]
            return f"{r[f'Real_{kind}3s']:.2f}x / {r[f'F4_{kind}3s_Med']:.2f}x [{r[f'F4_{kind}3s_P10']:.2f},{r[f'F4_{kind}3s_P90']:.2f}]"

        cl_headers = [
            "Lag",
            "Signed ACF(r)\nReal / F4 [10,90]",
            "Squared ACF(r^2)\nReal / F4 [10,90]",
            "Abs ACF(|r|)\nReal / F4 [10,90]",
            "Post-Shock\nWindow",
            "After Drop <-3s\nReal / F4 [10,90]",
            "After Rally >+3s\nReal / F4 [10,90]",
        ]
        cl_rows = [
            ["1h", _fmt_acf(1, "Signed"), _fmt_acf(1, "Sq"), _fmt_acf(1, "Abs"), "+1h", _fmt_bn(1, "Drop"), _fmt_bn(1, "Rally")],
            ["4h", _fmt_acf(4, "Signed"), _fmt_acf(4, "Sq"), _fmt_acf(4, "Abs"), "+4h", _fmt_bn(4, "Drop"), _fmt_bn(4, "Rally")],
            ["12h", _fmt_acf(12, "Signed"), _fmt_acf(12, "Sq"), _fmt_acf(12, "Abs"), "+12h", _fmt_bn(12, "Drop"), _fmt_bn(12, "Rally")],
            ["1d", _fmt_acf(24, "Signed"), _fmt_acf(24, "Sq"), _fmt_acf(24, "Abs"), "+24h", _fmt_bn(24, "Drop"), _fmt_bn(24, "Rally")],
            ["3d", _fmt_acf(72, "Signed"), _fmt_acf(72, "Sq"), _fmt_acf(72, "Abs"), "+72h", _fmt_bn(72, "Drop"), _fmt_bn(72, "Rally")],
            ["1w", _fmt_acf(168, "Signed"), _fmt_acf(168, "Sq"), _fmt_acf(168, "Abs"), "+1w", _fmt_bn(168, "Drop"), _fmt_bn(168, "Rally")],
            [
                "1mo/3mo",
                f"{acf_by_lag.loc[720, 'Real_Signed_ACF']:+.3f}/{acf_by_lag.loc[2160, 'Real_Signed_ACF']:+.3f} vs {acf_by_lag.loc[720, 'F4_Signed_Med']:+.3f}/{acf_by_lag.loc[2160, 'F4_Signed_Med']:+.3f}",
                f"{acf_by_lag.loc[720, 'Real_Sq_ACF']:+.3f}/{acf_by_lag.loc[2160, 'Real_Sq_ACF']:+.3f} vs {acf_by_lag.loc[720, 'F4_Sq_Med']:+.3f}/{acf_by_lag.loc[2160, 'F4_Sq_Med']:+.3f}",
                f"{acf_by_lag.loc[720, 'Real_Abs_ACF']:+.3f}/{acf_by_lag.loc[2160, 'Real_Abs_ACF']:+.3f} vs {acf_by_lag.loc[720, 'F4_Abs_Med']:+.3f}/{acf_by_lag.loc[2160, 'F4_Abs_Med']:+.3f}",
                "RMSE/R",
                f"Sq: {sq_rmse:.4f} / R={sq_r:.3f}",
                f"Abs: {abs_rmse:.4f} / R={abs_r:.3f}",
            ],
        ]
        draw_styled_table(
            ax,
            y_top=0.242,
            height=0.180,
            headers=cl_headers,
            rows=cl_rows,
            col_widths=[0.07, 0.19, 0.19, 0.19, 0.07, 0.145, 0.145],
            title="Table 13: Quantitative Signed vs. Squared/Absolute ACF (1h–3mo) & Post-Shock Bunching (40 Frozen F4 Paths vs. BTC 2017–2026-12)",
            font_size=5.5,
            title_size=6.8,
        )
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 15: Deleveraging-Cascade & Liquidity-Refill Tail Extension (Fig. 12)
        # =====================================================================
        fig, ax = new_a4_page()
        draw_header_footer(
            ax,
            15,
            total_pages,
            "15. Deleveraging-Cascade & Liquidity-Refill Tail Extension",
        )

        draw_formula_box(
            ax,
            y_top=0.935,
            height=0.148,
            title="Multi-Scale Persistence, Epoch-Blind Rydberg Cascades & 2027–2028 Forecast (v15, Thms. 766, 782)",
            title_size=6.45,
            lines=[
                (
                    r"• General Epoch-Blind Mechanics (v15): Keeps v14 uniform fragility OU ($2.10/0.94$), single threshold $1.10$, mild 3-phase tilts, Onsager collapse, crisp 30–46h climaxes,",
                    4.95,
                    0.019,
                ),
                (
                    r"  7d inter-leg spacing, and 4.5–6.5d Phase-2 rebounds ($104\text{--}152\mathrm{h}$); adds bounded $\sqrt{3}$-saturated $16\mathrm{d}/30\mathrm{d}/91\mathrm{d}$ weather + $m=91$ short cavity ($0.000\mathrm{e}{+}00$ v8 compat).",
                    4.85,
                    0.019,
                ),
                (
                    r"• Strict OOS Validation (Train 2018–24, Blind 2025–28): Held-out 2025 dd30 $28\mathrm{th}$ ($34.6\%$), 2026 dd30 $84\mathrm{th}$ ($36.1\%$, maxdn $78\mathrm{th}$); pooled dd30 $42.1\%$ (Real $42.0\%$).",
                    4.90,
                    0.020,
                ),
                (
                    r"• Healthy 2027–28 Forecast (400p from USD 50k): 2027 dd30 $25.1\%$ [$15.9,40.5\%$], $P(\geq 40\%)=11\%$, n30 $0.32$; 2028 $P(\geq 40\%)=10\%$, n30 $0.27$.",
                    5.05,
                    0.020,
                ),
                (
                    r"• Shape, Retrace & Multi-Scale Fit: dd30_vol $0.67$ (Real $0.66$), rebound $0.53$, Full 5d retrace $52.3\%$ (Real $53.0\%$!), Ep2 100x4y med $-29.3\%$ (Dec26 $45\%$).",
                    4.95,
                    0.019,
                ),
            ],
            bg="#FFF3E0",
            edge="#E65100",
        )

        embed_plot_image(
            fig,
            y_bottom=0.278,
            height=0.490,
            png_name="fig12_deleveraging_cascades_and_retraces.png",
            caption=r"Figure 12: Deleveraging-cascade audit (Real BTC 2017–2026-12-10 vs. F4): (A) Dec 2026 drop & bounce, (B) Epoch-2 worst 72h, (C) All-epochs coverage, (D) 5d retracements.",
            caption_size=6.5,
        )

        dc_df = pd.read_csv(os.path.join(DATA_DIR, "deleveraging_cascade_audit.csv"))
        dc_headers = [
            "Window",
            "Real Worst 72h",
            "F4 OFF\nMed [p10]",
            "F4 ON\nMed [p10, p90]",
            "Real <=-20/-26%\n(96h, /yr)",
            "F4 ON <=-20/-26%\n(96h, /yr)",
            "5d Peak Retrace\nReal / F4 ON",
        ]
        dc_rows = []
        for _, r in dc_df.iterrows():
            dc_rows.append([
                r["Window"],
                f"{r['Real_w72_pct']:+.1f}%",
                f"{r['F4_OFF_w72_med']:+.1f}% [{r['F4_OFF_w72_p10']:+.1f}%]",
                f"{r['F4_ON_w72_med']:+.1f}% [{r['F4_ON_w72_p10']:+.1f}%, {r['F4_ON_w72_p90']:+.1f}%]",
                f"{r['Real_casc20_yr']:.2f} / {r['Real_casc26_yr']:.2f}",
                f"{r['F4_ON_casc20_yr']:.2f} / {r['F4_ON_casc26_yr']:.2f}",
                f"{r['Real_ret5d_pct']:.1f}% / {r['F4_ON_ret5d_pct']:.1f}%",
            ])
        dc_rows.append([
            "Epoch-2 (100x4y)",
            "-31.1% (Dec26)",
            "-17.8% [-23.2%]",
            "-29.3% [-39.3%, -16.3%]",
            "Dec26: 0% -> 45%",
            "Full Med: -46.2%",
            "53.0% / 52.3%",
        ])
        draw_styled_table(
            ax,
            y_top=0.242,
            height=0.175,
            headers=dc_headers,
            rows=dc_rows,
            col_widths=[0.13, 0.11, 0.14, 0.19, 0.14, 0.14, 0.15],
            title="Table 14: All-Epochs Deleveraging-Cascade Speed & 5-Day Retracement Audit (Real BTC 2017–2026-12-10 vs. F4 ON/OFF)",
            font_size=5.5,
            title_size=6.8,
        )
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 16: Bidirectional Fast Moves & Calm-Compression Short Squeezes (Fig. 13)
        # =====================================================================
        fig, ax = new_a4_page()
        draw_header_footer(
            ax,
            16,
            total_pages,
            "16. Bidirectional Fast Moves & Calm-Compression Short Squeezes",
        )

        draw_formula_box(
            ax,
            y_top=0.935,
            height=0.148,
            title="Smooth-Spectrum Singlet E1 Impulses & 5-Wave 21-cm Hyperfine Calm Squeezes (v15, Thm. 783(ii),(iv) & Prop. 765)",
            title_size=6.55,
            lines=[
                (
                    r"• Smooth Para-Market Singlet E1 Impulses (v15, Thm. 783(ii)): Zero-mean 3–5h Gamma(5.0) impulses across 3.0–7.8% match era-free 6h sigma bands",
                    5.15,
                    0.019,
                ),
                (
                    r"  (s6_3..6 = 25.3/11.1/5.3/5.1 vs Real 25.1/11.2/5.3/4.0) and 2023–26 up6/dn6 = 5.1–5.6/yr without any 5% threshold step.",
                    5.25,
                    0.019,
                ),
                (
                    r"• Realistic 30d Calm Valleys & 5-Wave Squeezes (Thm. 783(iv)): Full 30d weather drops calm-base vol30 from $33.0\% \to 25.8\%$ (Apr19/Jan23/Aug26 at 58/46/48th!)",
                    5.05,
                    0.019,
                ),
                (
                    r"  and range30 to $9.28\%$ (Aug26 19th); bursty Gamma(0.22) 5-wave climbs + shelf-hold match 7d calm pullback ($27.6\%$ vs Real $30.0\%$).",
                    5.25,
                    0.020,
                ),
                (
                    r"• Joint Sharpness & 9y OOS Calibration (v15, 1000p): 14% 2026 calm pumps; g1 $3.96\%$ (Aug 26 50th!), vr72 $8.76$ (47th), pullback $-1.72\%$ (10th); 3/99 OOS outliers.",
                    4.95,
                    0.019,
                ),
            ],
            bg="#E8F5E9",
            edge="#2E7D32",
        )

        embed_plot_image(
            fig,
            y_bottom=0.278,
            height=0.490,
            png_name="fig13_short_squeezes_and_fast_moves.png",
            caption=r"Figure 13: Fast-move & calm-compression short-squeeze audit (Real BTC vs. F4): (A) Aug 2026 vs. F4, (B) 2026 rates, (C) VR(72h), (D) 7d giveback.",
            caption_size=6.2,
        )

        fm_df = pd.read_csv(os.path.join(DATA_DIR, "fast_move_squeeze_audit.csv"))
        fm_headers = [
            "Series / Window",
            "Ann Vol",
            "6h >= +5%\n(/yr [share])",
            "72h >= +20%\n(/yr [share])",
            "72h +20% Calm\n30d <=15% rng",
            "72h <= -20%\n(/yr [share])",
            "72h -20% Calm\n30d <=15% rng",
        ]
        fm_rows = []
        for _, r in fm_df.iterrows():
            def _fpair(rate, share):
                if pd.isna(share):
                    return f"{rate:.2f}/yr"
                return f"{rate:.2f} ({share:.0f}%)"
            fm_rows.append([
                r["Series"],
                f"{r['AnnVol_pct']:.1f}%",
                _fpair(r["r6h_up5_yr"], r["r6h_up5_share"]),
                _fpair(r["r72h_up20_yr"], r["r72h_up20_share"]),
                _fpair(r["r72h_up20_calm_yr"], r["r72h_up20_calm_share"]),
                _fpair(r["r72h_dn20_yr"], r["r72h_dn20_share"]),
                f"{r['r72h_dn20_calm_yr']:.2f}/yr",
            ])
        draw_styled_table(
            ax,
            y_top=0.242,
            height=0.185,
            headers=fm_headers,
            rows=fm_rows,
            col_widths=[0.24, 0.08, 0.13, 0.14, 0.15, 0.14, 0.12],
            title="Table 15: Fast-Move & Calm-Compression Short-Squeeze Frequency Audit (14d Debounce, Real BTC vs. F4 400x2026 & 40x9.3y)",
            font_size=5.4,
            title_size=6.7,
        )
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # PAGE 17: History-Conditioned Continuations, Real Halvings & Cycle Timing (v16-v17, Fig. 14)
        # =====================================================================
        fig, ax = new_a4_page()
        draw_header_footer(
            ax,
            17,
            total_pages,
            "17. History-Conditioned Continuations, Real Halvings & Cycle Timing (v17)",
        )

        draw_formula_box(
            ax,
            y_top=0.935,
            height=0.150,
            title="v15.1-v17 Upgrades: 7-State Kalman Continuations, Real Mainnet Halvings & Epoch-Invariant Oscillator",
            title_size=6.55,
            lines=[
                (
                    r"• Seamless History-Conditioned Continuations (v15.1–v15.2): 7-state causal log-variance Kalman filter + exact posterior sampling",
                    5.20,
                    0.019,
                ),
                (
                    r"  $\mathbf{z}_T \sim \mathcal{N}(\hat{\mathbf{z}}_T, \mathbf{P}_T)$ plus causal Bayesian discrete cascade posterior (Phase-2 A-B-C rebound vs. follow-through leg vs. chop).",
                    5.05,
                    0.019,
                ),
                (
                    r"• Exact Real Mainnet Halving Clock & Overrides (v16): Halvings 2/3/4 locked to 2016-07-09, 2020-05-11, 2024-04-20 UTC (H5 default 2028-04-17,",
                    5.15,
                    0.019,
                ),
                (
                    r"  overridable via future_halving_times_utc); aligns Q1 2024 ETF front-running and brings all 9 calendar-year volatilities into 39th–70th pct.",
                    5.15,
                    0.019,
                ),
                (
                    r"• Epoch-Invariant $m=103$ (365.25d) Oscillator & Conjugate Markup Momentum (v17): Normalizing softening by $u=\delta/\Delta x_k$ locks",
                    5.10,
                    0.019,
                ),
                (
                    r"  tops to 519–542d, bears to 389–394d, and lifts H2 2020 Dec31/Jul1 $\geq 3.16\times$ from 0.0% to 13.1% (real-like year end: 1.0% $\to$ 17.6%).",
                    5.10,
                    0.019,
                ),
            ],
            bg="#E3F2FD",
            edge="#1565C0",
        )

        embed_plot_image(
            fig,
            y_bottom=0.270,
            height=0.500,
            png_name="fig14_continuations_and_cycle_timing.png",
            caption=r"Figure 14: v17 History-conditioned continuations and real-halving cycle timing: (A) H2 2020 fan (cut 2020-06-24), (B) Dec 5 2026 post-climax fan, (C) 2016/2020/2024 cycle timing.",
            caption_size=6.2,
        )

        v17_headers = [
            "Benchmark Metric (400–1,000 Paths)",
            "Real BTC",
            "v16 (182.6d osc)",
            "v17 (m=103 + stack)",
            "Real Pct (v16 -> v17)",
        ]
        v17_rows = [
            ["2016 Cycle: Top / Top-to-Bottom", "526d / 363d", "674d / 253d", "519d / 389d", "1% / 68% -> 54% / 46%"],
            ["2020 Cycle: Top / Top-to-Bottom", "548d / 376d", "471d / 234d", "542d / 394d", "88% / 76% -> 52% / 47%"],
            ["2020 Cycle: First 2x / Steepest 90d End", "190d / 242d", "216d / 345d", "197d / 306d", "39% / 18% -> 47% / 29%"],
            ["2024 Cycle: Top / Steepest 90d End", "535d / 230d", "367d / 262d", "425d / 313d", "67% / 46% -> 69% / 32%"],
            ["H2 2020 Cont: Dec31/Jul1 >= 3.16x (med)", "3.16x", "0.0% (1.55x)", "13.1% (2.10x)", "p90: 2.06x -> 3.39x"],
            ["H2 2020 Cont: Q4 >= 2.66x / Real-like", "2.66x", "1.2% / 1.0%", "6.1% / 17.6%", "+40% Dec: 0.4% -> 5.6%"],
            ["Dec 5 2026 Cont (302h) / 18 Sharp Drops", "lo2d/hi4d 50%", "50% (0/0 >95/<5)", "49% (0/0 >95/<5)", "lo2d 55/22/17, hi4d 53/17/22"],
            ["9-yr ACF(|r|,24h/1w) & VR(1m) / 2027-28 >=40%", "0.139/0.100, 1.05", "0.137/0.094, 1.06", "0.140/0.092, 1.06", "2027/28 P(>=40%): 8% / 12%"],
        ]
        draw_styled_table(
            ax,
            y_top=0.238,
            height=0.185,
            headers=v17_headers,
            rows=v17_rows,
            col_widths=[0.30, 0.14, 0.17, 0.19, 0.20],
            title="Table 16: v16 -> v17 Verification Summary (Real-Halving Cycle Timing, H2 2020 Run Size, Dec 5 Continuations & 9-yr Stats)",
            font_size=5.3,
            title_size=6.6,
        )
        pdf.savefig(fig)
        plt.close(fig)

    print(f"Successfully generated {total_pages}-page typeset PDF report: {PDF_OUT}")


if __name__ == "__main__":
    build_pdf()
