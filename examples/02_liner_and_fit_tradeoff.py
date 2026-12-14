"""
Example 2: Prosthetic Liner & Socket Fit Design Trade-Offs

Answers: "How can a prosthetist or socket engineer use this tool to make design decisions?"

Demonstrates:
- Compares Silicone, Polyurethane Gel, TPE Cushion, and Pelite Foam/Fabric liners
- Across liner wall thicknesses (4 mm to 10 mm) and socket fit quality
  (tight contact vs. a liner-socket air gap of 0.5 / 1.5 / 3 mm)
- Reads out peak skin temperature for every design, ranks which design lever
  (fit, material, thickness) matters most, and checks each design against the
  35 degC sweat-onset threshold

Generates: ./assets/demos/02_liner_fit_tradeoff.png
"""

import dataclasses
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from amputee_thermal_model import (
    LINER_LIBRARY,
    ActivityProfile,
    Geometry,
    SubjectSpec,
    ThermalParameters,
    ThermalSimulator,
)

K_AIR = 0.026  # W/m-K, thermal conductivity of still air
SWEAT_THRESHOLD = 35.0  # degC skin temperature where sweating starts

# Categorical slots 1-4 (fixed order, one colour per liner)
LINER_COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600"]
TEXT = "#191919"
TEXT_MUTED = "#666666"
GRID = "#e5e5e5"


def style_axis(ax):
    """Recessive axes: light grid, no top/right spines."""
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#bbbbbb")
    ax.tick_params(colors=TEXT_MUTED, labelsize=9)


def main():

    output_dir = Path("./assets/demos")
    output_dir.mkdir(parents=True, exist_ok=True)

    # ----------------------------------------------------------------------
    # 1. Fixed subject (typical transtibial amputee) and conditions
    # ----------------------------------------------------------------------
    activity = ActivityProfile.rest_walk_rest()  # 10 min rest, 10 min walk, 15 min rest
    t_ambient = 30.0  # warm, humid day
    rh = 0.70

    def make_geometry():
        # Fresh object per run: the solver writes the liner radius into it
        return Geometry(
            length=0.14,  # 140 mm residual limb
            r_muscle_out=0.040,  # 40 mm muscle radius
            skin_thickness=0.005,  # 5 mm skin
            socket_thickness=0.004,  # 4 mm socket
        )

    # ----------------------------------------------------------------------
    # 2. Design space
    # ----------------------------------------------------------------------
    liner_types = {
        "Silicone": "silicone_standard",
        "Polyurethane gel": "polyurethane_gel",
        "TPE cushion": "tpe_cushion",
        "Pelite foam/fabric": "pelite_foam_fabric",
    }
    thickness_mm = np.array([4, 5, 6, 7, 8, 9, 10])

    # Socket fit = air gap between liner and socket (mm). Converted to an
    # area-specific contact resistance R'' = gap / k_air (m^2*K/W).
    fit_gaps_mm = {
        "Tight": 0.0,
        "Minor gap": 0.5,
        "Moderate gap": 1.5,
        "Poor fit": 3.0,
    }
    fit_labels = [f"{name}\n{gap:g} mm" for name, gap in fit_gaps_mm.items()]

    # ----------------------------------------------------------------------
    # 3. Run simulation grid
    # ----------------------------------------------------------------------
    n_sims = len(liner_types) * len(thickness_mm) * len(fit_gaps_mm)

    sim = ThermalSimulator(t_eval=np.linspace(0, 35 * 60, 211), activity=activity)
    peak_skin = {}  # liner -> array [thickness, fit]
    curves = {}  # (liner, thickness, fit) -> SimulationResult

    for liner_name, liner_key in liner_types.items():
        peak_skin[liner_name] = np.zeros((len(thickness_mm), len(fit_gaps_mm)))
        for i, thickness in enumerate(thickness_mm):
            # Liner thickness is a property of the liner itself
            liner = dataclasses.replace(LINER_LIBRARY[liner_key], thickness_m=thickness / 1000.0)
            for j, (fit_name, gap_mm) in enumerate(fit_gaps_mm.items()):
                params = ThermalParameters(
                    t_ambient=t_ambient,
                    rh=rh,
                    perfusion_scale=1.0,
                    interface_gap_resistance=(gap_mm / 1000.0) / K_AIR,
                )
                spec = SubjectSpec(
                    subject_id=f"DESIGN_{liner_key}_{thickness}mm_{gap_mm}mm",
                    condition="healthy",
                    geometry=make_geometry(),
                    liner=liner,
                    params=params,
                )
                res = sim.simulate(spec)
                peak_skin[liner_name][i, j] = np.max(res.T_skin_intact)
                curves[(liner_name, thickness, fit_name)] = res

    # ----------------------------------------------------------------------
    # 4. Which design lever matters most?
    # ----------------------------------------------------------------------
    all_peaks = np.stack(list(peak_skin.values()))  # [liner, thickness, fit]
    effect_fit = np.mean(all_peaks[:, :, -1] - all_peaks[:, :, 0])
    liner_means = all_peaks.mean(axis=(1, 2))
    effect_material = liner_means.max() - liner_means.min()
    effect_thickness = np.mean(all_peaks[:, -1, :] - all_peaks[:, 0, :])
    n_over = int(np.sum(all_peaks > SWEAT_THRESHOLD))

    names = list(liner_types)
    flat_best = np.unravel_index(np.argmin(all_peaks), all_peaks.shape)
    flat_worst = np.unravel_index(np.argmax(all_peaks), all_peaks.shape)
    fit_names = list(fit_gaps_mm)
    best = (names[flat_best[0]], thickness_mm[flat_best[1]], fit_names[flat_best[2]])
    worst = (names[flat_worst[0]], thickness_mm[flat_worst[1]], fit_names[flat_worst[2]])

    # ----------------------------------------------------------------------
    # 5. Figure
    # ----------------------------------------------------------------------
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "text.color": TEXT,
            "axes.labelcolor": TEXT,
            "axes.titlecolor": TEXT,
        }
    )

    fig = plt.figure(figsize=(17, 11.5))
    gs = fig.add_gridspec(
        2,
        12,
        height_ratios=[1.0, 1.0],
        hspace=0.42,
        wspace=1.2,
        left=0.06,
        right=0.94,
        top=0.84,
        bottom=0.07,
    )

    # --- Top row: peak skin temperature for every design (small multiples) ---
    vmin, vmax = all_peaks.min(), all_peaks.max()
    cmap = plt.cm.Oranges
    heat_axes = []
    for k, liner_name in enumerate(names):
        ax = fig.add_subplot(gs[0, 3 * k : 3 * k + 3])
        heat_axes.append(ax)
        data = peak_skin[liner_name]
        im = ax.imshow(data, cmap=cmap, vmin=vmin, vmax=vmax, aspect="auto")
        for i in range(data.shape[0]):
            for j in range(data.shape[1]):
                frac = (data[i, j] - vmin) / (vmax - vmin + 1e-12)
                ax.text(
                    j,
                    i,
                    f"{data[i, j]:.2f}",
                    ha="center",
                    va="center",
                    fontsize=8,
                    color="white" if frac > 0.6 else TEXT,
                )
        ax.set_xticks(range(len(fit_labels)))
        ax.set_xticklabels(fit_labels, fontsize=8)
        ax.set_yticks(range(len(thickness_mm)))
        ax.set_yticklabels([f"{t} mm" for t in thickness_mm] if k == 0 else [], fontsize=9)
        ax.tick_params(length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)
        k_val = LINER_LIBRARY[liner_types[liner_name]].k
        ax.set_title(
            f"{liner_name}  (k = {k_val} W/m·K)", fontsize=11, fontweight="bold", color=TEXT, pad=8
        )
        ax.add_patch(
            plt.Rectangle(
                (-0.5, -0.5),
                data.shape[1],
                data.shape[0],
                fill=False,
                edgecolor=LINER_COLORS[k],
                linewidth=3,
                clip_on=False,
            )
        )
        if k == 0:
            ax.set_ylabel("Liner wall thickness", fontsize=10)
    cbar = fig.colorbar(im, ax=heat_axes, fraction=0.015, pad=0.015)
    cbar.set_label("Peak skin temperature (°C)", fontsize=10)
    cbar.outline.set_visible(False)
    fig.text(
        0.06,
        0.885,
        "A.  Peak skin temperature for every design  "
        "(columns = socket fit / liner-socket air gap, rows = liner thickness)",
        fontsize=12,
        fontweight="bold",
    )

    # --- Bottom-left: effect of socket fit (6 mm liners) ---
    ax_fit = fig.add_subplot(gs[1, 0:4])
    style_axis(ax_fit)
    gaps = np.array(list(fit_gaps_mm.values()))
    i6 = int(np.where(thickness_mm == 6)[0][0])
    for k, liner_name in enumerate(names):
        y = peak_skin[liner_name][i6, :]
        ax_fit.plot(
            gaps,
            y,
            "-o",
            color=LINER_COLORS[k],
            linewidth=2,
            markersize=7,
            markeredgecolor="white",
            markeredgewidth=1.5,
            label=liner_name,
        )
    ax_fit.set_xlabel("Liner-socket air gap (mm)", fontsize=10)
    ax_fit.set_ylabel("Peak skin temperature (°C)", fontsize=10)
    ax_fit.set_title(
        f"B.  Socket fit: poor fit adds +{effect_fit:.2f} °C\n(6 mm liners)",
        fontsize=11,
        fontweight="bold",
        loc="left",
    )
    ax_fit.legend(fontsize=9, frameon=False, loc="upper left")

    # --- Bottom-middle: effect of thickness (tight fit) ---
    ax_th = fig.add_subplot(gs[1, 4:8], sharey=ax_fit)
    style_axis(ax_th)
    for k, liner_name in enumerate(names):
        y = peak_skin[liner_name][:, 0]
        ax_th.plot(
            thickness_mm,
            y,
            "-o",
            color=LINER_COLORS[k],
            linewidth=2,
            markersize=7,
            markeredgecolor="white",
            markeredgewidth=1.5,
            label=liner_name,
        )
    ax_th.set_xlabel("Liner wall thickness (mm)", fontsize=10)
    ax_th.set_title(
        f"C.  Thickness: 4 → 10 mm changes {effect_thickness:+.2f} °C\n"
        f"Material spread: {effect_material:.2f} °C (tight fit)",
        fontsize=11,
        fontweight="bold",
        loc="left",
    )
    ax_th.legend(fontsize=9, frameon=False, loc="upper left")

    # --- Bottom-right: best vs worst design over the session ---
    ax_ts = fig.add_subplot(gs[1, 8:12])
    style_axis(ax_ts)
    ax_ts.axvspan(10, 20, color="#f2f2f2", zorder=0)
    ax_ts.text(
        15, SWEAT_THRESHOLD - 0.12, "walking", ha="center", va="top", fontsize=9, color=TEXT_MUTED
    )
    for (liner_name, th, fit_name), tag, ls in ((best, "Coolest", "-"), (worst, "Warmest", "--")):
        res = curves[(liner_name, th, fit_name)]
        color = LINER_COLORS[names.index(liner_name)]
        ax_ts.plot(
            res.time_min,
            res.T_skin_intact,
            ls,
            color=color,
            linewidth=2,
            label=f"{tag}: {liner_name}, {th} mm, {fit_name.lower()}",
        )
    ax_ts.axhline(SWEAT_THRESHOLD, color="#ec4647", linewidth=1.5, linestyle=":")
    ax_ts.text(
        0.5, SWEAT_THRESHOLD + 0.04, "35 °C sweat onset", fontsize=9, color=TEXT_MUTED, va="bottom"
    )
    ax_ts.set_ylim(32.3, SWEAT_THRESHOLD + 0.35)
    ax_ts.set_xlim(0, 35)
    ax_ts.set_xlabel("Time (min)", fontsize=10)
    ax_ts.set_ylabel("Skin temperature (°C)", fontsize=10)
    ax_ts.set_title(
        "D.  Coolest vs warmest design over the session", fontsize=11, fontweight="bold", loc="left"
    )
    ax_ts.legend(fontsize=8.5, frameon=False, loc="lower right")

    # --- Headline ---
    verdict = (
        "No design reaches the 35 °C sweat-onset threshold"
        if n_over == 0
        else f"{n_over} of {n_sims} designs exceed 35 °C sweat onset"
    )
    fig.suptitle(
        "Prosthetic liner & socket fit: what drives skin temperature?",
        fontsize=16,
        fontweight="bold",
        x=0.06,
        ha="left",
        y=0.985,
    )
    fig.text(
        0.06,
        0.915,
        f"Transtibial subject, {t_ambient:.0f} °C ambient, {rh*100:.0f}% RH, 10 min rest → "
        f"10 min walk → 15 min rest.\nSocket fit is the biggest lever "
        f"(+{effect_fit:.2f} °C); liner material {effect_material:.2f} °C; thickness "
        f"{effect_thickness:+.2f} °C.   {verdict}.",
        fontsize=10.5,
        color=TEXT_MUTED,
        va="bottom",
        linespacing=1.5,
    )

    fig.savefig(output_dir / "02_liner_fit_tradeoff.png", dpi=200, facecolor="white")

    # ----------------------------------------------------------------------
    # 6. Design recommendations
    # ----------------------------------------------------------------------
    print("=" * 70)
    print("Example 2: prosthetic liner and socket fit design trade-offs")
    print("=" * 70)
    print(f"Figure saved to {output_dir / '02_liner_fit_tradeoff.png'}")
    print("\nDesign summary (peak skin temperature):")
    print(f"  Effect of poor socket fit (vs tight): {effect_fit:+.2f} degC")
    print(f"  Spread between liner materials:       {effect_material:.2f} degC")
    print(f"  Effect of liner thickness (10 vs 4 mm): {effect_thickness:+.2f} degC")
    print(f"  Coolest design: {best[0]}, {best[1]} mm, {best[2]} -> {all_peaks.min():.2f} degC")
    print(f"  Warmest design: {worst[0]}, {worst[1]} mm, {worst[2]} -> {all_peaks.max():.2f} degC")
    for k, liner_name in enumerate(names):
        print(f"  {liner_name:<20} mean peak skin {liner_means[k]:.2f} degC")
    print(f"  {verdict.replace('°C', 'degC')}.")


if __name__ == "__main__":
    main()
