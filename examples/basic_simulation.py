"""
Example: Basic thermal simulation for a single subject.

Demonstrates creating a subject, running simulation, and analyzing results.
"""

from pathlib import Path

import matplotlib.pyplot as plt

from amputee_thermal_model import (
    LINER_LIBRARY,
    Geometry,
    SubjectSpec,
    ThermalParameters,
    ThermalSimulator,
)


def main():

    # Create subject geometry
    geometry = Geometry(
        length=0.14,  # 140 mm residual limb
        r_muscle_out=0.040,  # 40 mm muscle radius
        skin_thickness=0.005,  # 5 mm skin
        socket_thickness=0.004,  # 4 mm socket
    )

    # Choose liner
    liner = LINER_LIBRARY["silicone_standard"]

    # Thermal parameters
    params = ThermalParameters(
        t_ambient=25.0,  # Room temperature
        rh=0.50,  # 50% humidity
        q_walk_muscle_vol=2800.0,  # Walking metabolic heat
        perfusion_scale=1.0,  # Healthy perfusion
    )

    # Create subject specification
    spec = SubjectSpec(
        subject_id="EXAMPLE_001",
        condition="healthy",
        geometry=geometry,
        liner=liner,
        params=params,
    )

    # Run simulation
    sim = ThermalSimulator()
    result = sim.simulate(spec)

    # Print key results
    print("=== Basic thermal simulation ===")
    print(f"Subject: {spec.subject_id} ({spec.condition})")
    print(f"Protocol: {result.time_min[-1]:.0f} min, {len(result.time_min)} output points")
    print(f"Skin initial: {result.T_skin_intact[0]:.2f} degC")
    print(f"Skin maximum: {result.T_skin_intact.max():.2f} degC")
    print(f"Skin final: {result.T_skin_intact[-1]:.2f} degC")
    print(f"Socket final: {result.T_socket[-1]:.2f} degC")

    # Plot results
    fig, axes = plt.subplots(2, 2, figsize=(12, 10))

    # Temperature time series
    ax = axes[0, 0]
    ax.plot(result.time_min, result.T_muscle, label="Muscle", linewidth=2)
    ax.plot(result.time_min, result.T_skin_intact, label="Skin (intact)", linewidth=2)
    ax.plot(
        result.time_min,
        result.T_skin_localized,
        label="Skin (localized)",
        linewidth=2,
        linestyle="--",
    )
    ax.plot(result.time_min, result.T_liner_intact, label="Liner (intact)", linewidth=2)
    ax.plot(
        result.time_min,
        result.T_liner_localized,
        label="Liner (localized)",
        linewidth=2,
        linestyle="--",
    )
    ax.plot(result.time_min, result.T_socket, label="Socket", linewidth=2)
    ax.set_xlabel("Time (min)")
    ax.set_ylabel("Temperature (°C)")
    ax.set_title("Temperature Time Series")
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)

    # Activity overlay
    ax2 = ax.twinx()
    ax2.plot(result.time_min, result.activity, "k:", label="Activity", alpha=0.5)
    ax2.set_ylabel("Activity Level", color="k")
    ax2.set_ylim(-0.1, 1.1)

    # Hotspot differential
    ax = axes[0, 1]
    ax.plot(result.time_min, result.hotspot_diff(), "r-", linewidth=2)
    ax.set_xlabel("Time (min)")
    ax.set_ylabel("ΔT (°C)")
    ax.set_title("Localized - Intact Skin Difference")
    ax.grid(True, alpha=0.3)

    # Skin-liner gradient
    ax = axes[1, 0]
    ax.plot(result.time_min, result.skin_liner_grad(), "b-", linewidth=2)
    ax.set_xlabel("Time (min)")
    ax.set_ylabel("ΔT (°C)")
    ax.set_title("Skin - Liner Gradient (Intact)")
    ax.grid(True, alpha=0.3)

    # Mean temperatures
    ax = axes[1, 1]
    ax.plot(result.time_min, result.mean_skin(), label="Mean Skin", linewidth=2)
    ax.plot(result.time_min, result.mean_liner(), label="Mean Liner", linewidth=2)
    ax.plot(result.time_min, result.T_socket, label="Socket", linewidth=2)
    ax.set_xlabel("Time (min)")
    ax.set_ylabel("Temperature (°C)")
    ax.set_title("Area-Weighted Mean Temperatures")
    ax.legend()
    ax.grid(True, alpha=0.3)

    plt.tight_layout()

    # Save plot
    output_dir = Path("./example_output")
    output_dir.mkdir(exist_ok=True)
    plt.savefig(output_dir / "basic_simulation.png", dpi=150)
    plt.close(fig)

    # Demonstrate different conditions
    print("\nCondition comparison:")
    print("condition                 final skin (degC)   max hotspot deltaT (degC)")

    conditions = ["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"]
    for cond in conditions:
        spec.condition = cond
        # Reset condition-specific parameters before applying each case.
        spec.params.perfusion_scale = 1.0
        spec.params.hotspot_heat_w = 0.0
        spec.params.loc_gap_resistance = 0.0
        spec.params.loc_moisture_boost = 1.0
        if cond == "diabetic_vascular":
            spec.params.perfusion_scale = 0.5
        elif cond == "pre_ulcer_hotspot":
            spec.params.hotspot_heat_w = 1.0
            spec.params.loc_gap_resistance = 0.0
        elif cond == "ulcer_wound":
            spec.params.perfusion_scale = 0.8
            spec.params.hotspot_heat_w = 0.5
            spec.params.loc_gap_resistance = 2.0
            spec.params.loc_moisture_boost = 2.0

        result = sim.simulate(spec)
        print(
            f"{cond:<25} {result.T_skin_intact[-1]:>14.2f}"
            f" {result.hotspot_diff().max():>20.2f}"
        )

    print(f"\nSaved figure: {output_dir / 'basic_simulation.png'}")


if __name__ == "__main__":
    main()
