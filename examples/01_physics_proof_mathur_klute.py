"""
Example 1: Physics-Informed Benchmark Comparison — Mathur 2016 & Klute 2014

Compares simulated trajectories with sparse literature targets and explores
parameter sensitivity. This is a synthetic-model benchmark, not clinical validation.

Demonstrates:
1. Cool (10°C) vs. warm (25°C) ambient response
2. Default vs. fitted trajectories, RMSE, and literature-range parameter checks
3. Humidity response (35% vs. 85% RH at 30°C)

Generates: ./assets/demos/01_physics_fidelity.png
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from amputee_thermal_model import (
    LINER_LIBRARY,
    Geometry,
    SubjectSpec,
    ThermalParameters,
    ThermalSimulator,
    compare_to_benchmark,
    fit_to_benchmark,
    get_benchmark,
    run_benchmark_suite,
)


def main():

    output_dir = Path("./assets/demos")
    output_dir.mkdir(parents=True, exist_ok=True)

    # ----------------------------------------------------------------------
    # 1. Baseline subject matching Mathur 25°C Subject 1 (typical transtibial)
    # ----------------------------------------------------------------------

    geometry = Geometry(
        length=0.14,  # 140 mm residual limb
        r_muscle_out=0.040,  # 40 mm muscle radius
        skin_thickness=0.005,  # 5 mm skin
        socket_thickness=0.004,  # 4 mm socket
    )

    liner = LINER_LIBRARY["silicone_standard"]

    params = ThermalParameters(
        t_ambient=25.0,
        rh=0.50,
        q_basal_muscle_vol=700.0,
        q_walk_muscle_vol=2800.0,
        perfusion_scale=1.0,
        t_core=37.0,
        t_arterial=35.0,  # Peripheral arterial temp
    )

    spec = SubjectSpec(
        subject_id="MATHUR_25C_SUBJ1",
        condition="healthy",
        geometry=geometry,
        liner=liner,
        params=params,
    )

    # ----------------------------------------------------------------------
    # 2. Run pre-fit simulation (default parameters)
    # ----------------------------------------------------------------------
    sim = ThermalSimulator(t_eval=np.linspace(0, 35 * 60, 200))
    result_pre = sim.simulate(spec)

    # ----------------------------------------------------------------------
    # 3. Fit key parameters to Mathur 25°C benchmark
    # ----------------------------------------------------------------------
    param_names = ["h_socket_base", "q_walk_muscle_vol", "perfusion_scale"]
    initial_guess = [6.0, 2800.0, 1.0]
    bounds = [(2.0, 20.0), (1000.0, 5000.0), (0.3, 2.0)]

    fit_result = fit_to_benchmark(
        "mathur_25c_subject1",
        param_names,
        initial_guess,
        bounds,
    )

    pre_fit_rmse = compare_to_benchmark("mathur_25c_subject1").rmse

    # ----------------------------------------------------------------------
    # 4. Run post-fit simulation
    # ----------------------------------------------------------------------
    fitted_params = fit_result["fitted_params"]
    params_post = ThermalParameters(
        t_ambient=25.0,
        rh=0.50,
        q_basal_muscle_vol=700.0,
        q_walk_muscle_vol=fitted_params["q_walk_muscle_vol"],
        perfusion_scale=fitted_params["perfusion_scale"],
        t_core=37.0,
        t_arterial=35.0,
        h_socket_base=fitted_params["h_socket_base"],
    )
    spec_post = SubjectSpec(
        subject_id="MATHUR_25C_SUBJ1_FITTED",
        condition="healthy",
        geometry=geometry,
        liner=liner,
        params=params_post,
    )
    result_post = sim.simulate(spec_post)

    # ----------------------------------------------------------------------
    # 5. Get benchmark targets
    # ----------------------------------------------------------------------
    benchmark = get_benchmark("mathur_25c_subject1")
    targets = benchmark.target_temperatures
    target_times = {
        "skin_rest_start": 0,
        "skin_pre_walk": 10,
        "skin_walk_end": 20,
        "skin_rest_end": 35,
    }

    # ----------------------------------------------------------------------
    # 6. Humidity sweep at 30°C
    # ----------------------------------------------------------------------
    results_humidity = {}
    for rh in [0.35, 0.60, 0.85]:
        p = ThermalParameters(
            t_ambient=30.0,
            rh=rh,
            q_basal_muscle_vol=700.0,
            q_walk_muscle_vol=fitted_params["q_walk_muscle_vol"],
            perfusion_scale=fitted_params["perfusion_scale"],
            h_socket_base=fitted_params["h_socket_base"],
            t_core=37.0,
            t_arterial=35.0,
        )
        s = SubjectSpec(
            subject_id=f"HUMIDITY_{int(rh*100)}",
            condition="healthy",
            geometry=geometry,
            liner=liner,
            params=p,
        )
        results_humidity[rh] = sim.simulate(s)

    # ----------------------------------------------------------------------
    # 7. Cool vs Warm (10°C vs 25°C)
    # ----------------------------------------------------------------------
    results_temp = {}
    for t_amb in [10.0, 25.0]:
        p = ThermalParameters(
            t_ambient=t_amb,
            rh=0.50,
            q_basal_muscle_vol=700.0,
            q_walk_muscle_vol=fitted_params["q_walk_muscle_vol"],
            perfusion_scale=fitted_params["perfusion_scale"],
            h_socket_base=fitted_params["h_socket_base"],
            t_core=37.0,
            t_arterial=35.0,
        )
        s = SubjectSpec(
            subject_id=f"TEMP_{int(t_amb)}C",
            condition="healthy",
            geometry=geometry,
            liner=liner,
            params=p,
        )
        results_temp[t_amb] = sim.simulate(s)

    # ----------------------------------------------------------------------
    # 8. Plot everything
    # ----------------------------------------------------------------------
    fig = plt.figure(figsize=(18, 13), layout="constrained")
    gs = fig.add_gridspec(3, 3)

    # Color scheme
    colors = {
        "skin": "#e74c3c",
        "liner": "#3498db",
        "muscle": "#2ecc71",
        "socket": "#9b59b6",
        "target": "#2c3e50",
        "prefit": "#95a5a6",
        "postfit": "#e67e22",
    }

    # --- Subplot 1: Pre-fit vs Post-fit at 25°C ---
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.plot(
        result_pre.time_min,
        result_pre.T_skin_intact,
        color=colors["prefit"],
        linewidth=2,
        label="Pre-fit (default params)",
        alpha=0.8,
    )
    ax1.plot(
        result_post.time_min,
        result_post.T_skin_intact,
        color=colors["postfit"],
        linewidth=2,
        label="Post-fit (optimized)",
        alpha=0.9,
    )
    # Benchmark targets
    for key, temp in targets.items():
        if key in target_times:
            ax1.plot(
                target_times[key],
                temp,
                "ko",
                markersize=10,
                label="Mathur 25°C Subject 1" if key == "skin_rest_start" else "",
                markerfacecolor="none",
                markeredgewidth=2,
            )
    ax1.set_xlabel("Time (min)", fontsize=11)
    ax1.set_ylabel("Skin Temperature (°C)", fontsize=11)
    ax1.set_title("Mathur 25°C: Default vs fitted", fontsize=11, fontweight="bold")
    ax1.legend(fontsize=9, loc="upper left")
    ax1.grid(True, alpha=0.3)
    ax1.set_ylim(28, 38)
    # RMSE annotation
    ax1.text(
        0.98,
        0.03,
        f'Pre-fit RMSE: {pre_fit_rmse:.2f}°C\nPost-fit RMSE: {fit_result["final_rmse"]:.2f}°C',
        transform=ax1.transAxes,
        fontsize=10,
        verticalalignment="bottom",
        horizontalalignment="right",
        bbox={"boxstyle": "round", "facecolor": "wheat", "alpha": 0.8},
    )

    # --- Subplot 2: Full temperature profile (post-fit) ---
    ax2 = fig.add_subplot(gs[0, 1])
    ax2.plot(
        result_post.time_min,
        result_post.T_muscle,
        label="Muscle",
        color=colors["muscle"],
        linewidth=1.5,
    )
    ax2.plot(
        result_post.time_min,
        result_post.T_skin_intact,
        label="Skin (intact)",
        color=colors["skin"],
        linewidth=2,
    )
    ax2.plot(
        result_post.time_min,
        result_post.T_liner_intact,
        label="Liner (intact)",
        color=colors["liner"],
        linewidth=1.5,
    )
    ax2.plot(
        result_post.time_min,
        result_post.T_socket,
        label="Socket",
        color=colors["socket"],
        linewidth=1.5,
    )
    # Activity overlay
    ax2_twin = ax2.twinx()
    ax2_twin.plot(
        result_post.time_min, result_post.activity, "k:", label="Activity", alpha=0.5, linewidth=2
    )
    ax2_twin.set_ylabel("Activity", color="k", fontsize=9, rotation=270, labelpad=14)
    ax2_twin.set_ylim(-0.1, 1.1)
    ax2.set_xlabel("Time (min)", fontsize=11)
    ax2.set_ylabel("Temperature (°C)", fontsize=11)
    ax2.set_title("Post-fit thermal profile (25°C, 50% RH)", fontsize=11, fontweight="bold")
    ax2.legend(fontsize=9, loc="upper left")
    ax2.grid(True, alpha=0.3)
    ax2.set_ylim(28, 38)

    # --- Subplot 3: Hotspot differential (should be ~0 for healthy) ---
    ax3 = fig.add_subplot(gs[0, 2])
    ax3.plot(result_post.time_min, result_post.hotspot_diff(), "r-", linewidth=2)
    ax3.set_xlabel("Time (min)", fontsize=11)
    ax3.set_ylabel("Localized − intact ΔT (°C)", fontsize=10)
    ax3.set_title("Healthy control: localized–intact ΔT", fontsize=11, fontweight="bold")
    ax3.grid(True, alpha=0.3)
    ax3.set_ylim(-0.5, 1.0)

    # --- Subplot 4: Cool (10°C) vs Warm (25°C) ---
    ax4 = fig.add_subplot(gs[1, 0])
    for t_amb, res in results_temp.items():
        color = colors["skin"] if t_amb == 25.0 else "#3498db"
        label = f"{int(t_amb)}°C Ambient"
        ax4.plot(res.time_min, res.T_skin_intact, label=label, color=color, linewidth=2)
        ax4.plot(res.time_min, res.T_liner_intact, "--", color=color, linewidth=1.5, alpha=0.7)
    ax4.set_xlabel("Time (min)", fontsize=11)
    ax4.set_ylabel("Temperature (°C)", fontsize=11)
    ax4.set_title("Ambient response: 10°C vs 25°C", fontsize=11, fontweight="bold")
    ax4.legend(fontsize=9)
    ax4.grid(True, alpha=0.3)
    ax4.set_ylim(22, 38)

    # --- Subplot 5: Humidity sweep at 30°C ---
    ax5 = fig.add_subplot(gs[1, 1])
    humidity_colors = {0.35: "#e67e22", 0.60: "#f39c12", 0.85: "#e74c3c"}
    for rh, res in results_humidity.items():
        color = humidity_colors[rh]
        label = f"{int(rh*100)}% RH"
        ax5.plot(res.time_min, res.T_skin_intact, label=label, color=color, linewidth=2)
        ax5.plot(res.time_min, res.T_liner_intact, "--", color=color, linewidth=1.5, alpha=0.7)
    ax5.set_xlabel("Time (min)", fontsize=11)
    ax5.set_ylabel("Temperature (°C)", fontsize=11)
    ax5.set_title("Humidity response at 30°C", fontsize=11, fontweight="bold")
    ax5.legend(fontsize=9)
    ax5.grid(True, alpha=0.3)
    ax5.set_ylim(28, 40)

    # --- Subplot 6: Skin-Liner Gradient ---
    ax6 = fig.add_subplot(gs[1, 2])
    for rh, res in results_humidity.items():
        color = humidity_colors[rh]
        label = f"{int(rh*100)}% RH"
        grad = res.T_skin_intact - res.T_liner_intact
        ax6.plot(res.time_min, grad, label=label, color=color, linewidth=2)
    ax6.set_xlabel("Time (min)", fontsize=11)
    ax6.set_ylabel("Skin - Liner Gradient (°C)", fontsize=11)
    ax6.set_title("Skin–liner gradient vs humidity", fontsize=11, fontweight="bold")
    ax6.legend(fontsize=9)
    ax6.grid(True, alpha=0.3)

    # --- Subplot 7: Fitted parameter plausibility ---
    ax7 = fig.add_subplot(gs[2, :])
    ax7.axis("off")

    # Check fitted values against the displayed ranges rather than assuming plausibility.
    parameter_specs = [
        ("h_socket_base (socket convective coeff.)", "h_socket_base", 5.0, 15.0, ".2f", "W/m²·K"),
        ("q_walk_muscle_vol (walk metabolic)", "q_walk_muscle_vol", 2000.0, 4000.0, ".0f", "W/m³"),
        ("perfusion_scale (global)", "perfusion_scale", 0.5, 1.5, ".2f", "-"),
    ]
    param_data = [["Parameter", "Fitted Value", "Literature Range", "Units", "Range Check"]]
    range_status = {}
    for i, (label, key, lower, upper, fmt, units) in enumerate(parameter_specs):
        value = fitted_params[key]
        if value < lower:
            status = "Below range"
        elif value > upper:
            status = "Above range"
        else:
            status = "Within range"
        if np.isclose(value, bounds[i][0]) or np.isclose(value, bounds[i][1]):
            status += "; at bound"
        range_status[key] = status
        range_label = f"{lower:g}–{upper:g}" + (
            " (healthy=1.0)" if key == "perfusion_scale" else ""
        )
        param_data.append([label, format(value, fmt), range_label, units, status])

    table = ax7.table(
        cellText=param_data,
        cellLoc="center",
        colWidths=[0.29, 0.13, 0.22, 0.13, 0.23],
        bbox=[0.0, 0.22, 1.0, 0.62],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(11)

    for i in range(5):
        table[(0, i)].set_facecolor("#34495e")
        table[(0, i)].set_text_props(weight="bold", color="white")
    for row in range(1, 4):
        status = param_data[row][-1]
        if status != "Within range":
            table[(row, 4)].set_facecolor("#fdecea")

    ax7.set_title(
        "Fitted parameters and literature-range check (Mathur 25°C Subject 1)",
        fontsize=12,
        fontweight="bold",
        pad=12,
    )
    ax7.text(
        0.0,
        0.05,
        "Fit uses three sparse target points. Boundary-hitting or out-of-range values indicate "
        "limited identifiability; this is not independent clinical validation.",
        transform=ax7.transAxes,
        fontsize=10,
        color="#555555",
    )

    fig.suptitle(
        "Physics-Informed Thermal Model: Benchmark Comparison\n"
        "Mathur et al. (2016) & Klute et al. (2014)",
        fontsize=15,
        fontweight="bold",
    )

    output_path = output_dir / "01_physics_fidelity.png"
    fig.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)

    # ----------------------------------------------------------------------
    # 9. Run full benchmark suite and print an explicit, non-promissory summary
    # ----------------------------------------------------------------------
    suite = run_benchmark_suite()
    print("=== Physics-informed benchmark comparison ===")
    print(suite[["benchmark", "rmse", "rmse_excluding_initial_c"]].to_string(index=False))
    print(f"Default RMSE (Mathur 25°C): {pre_fit_rmse:.3f} °C")
    print(f"Fitted RMSE (Mathur 25°C): {fit_result['final_rmse']:.3f} °C")
    for key, status in range_status.items():
        print(f"  {key}: {fitted_params[key]:.3g} ({status})")
    print(f"Saved figure: {output_path}")
    print(
        "Note: Benchmark targets are sparse (three skin-temperature points per subject); "
        "boundary-hitting fits indicate limited identifiability, not clinical validation."
    )


if __name__ == "__main__":
    main()
