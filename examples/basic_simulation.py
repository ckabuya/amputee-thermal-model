"""
Example: Basic thermal simulation for a single subject.

Demonstrates creating a subject, running simulation, and analyzing results.
"""

import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path

from amputee_thermal_model import (
    ThermalSimulator,
    SubjectSpec,
    Geometry,
    LINER_LIBRARY,
    ThermalParameters,
    ActivityProfile,
    DEFAULT_ACTIVITY,
)


def main():
    print("=" * 60)
    print("Basic Thermal Simulation Example")
    print("=" * 60)

    # Create subject geometry
    geometry = Geometry(
        length=0.14,          # 140 mm residual limb
        r_muscle_out=0.040,   # 40 mm muscle radius
        skin_thickness=0.005, # 5 mm skin
        socket_thickness=0.004, # 4 mm socket
    )

    # Choose liner
    liner = LINER_LIBRARY["silicone_standard"]
    print(f"Liner: {liner.name}, k={liner.k} W/m-K, thickness={liner.thickness_m*1000:.1f} mm")

    # Thermal parameters
    params = ThermalParameters(
        t_ambient=25.0,       # Room temperature
        rh=0.50,              # 50% humidity
        q_walk_muscle_vol=2800.0,  # Walking metabolic heat
        perfusion_scale=1.0,       # Healthy perfusion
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
    print("\nRunning simulation...")
    sim = ThermalSimulator()
    result = sim.simulate(spec)

    # Print key results
    print(f"\nSimulation completed: {len(result.time_min)} time points")
    print(f"Time span: {result.time_min[0]:.1f} - {result.time_min[-1]:.1f} min")
    print(f"Initial skin temp: {result.T_skin_intact[0]:.2f}°C")
    print(f"Peak skin temp: {np.max(result.T_skin_intact):.2f}°C")
    print(f"Final skin temp: {result.T_skin_intact[-1]:.2f}°C")
    print(f"Net change: {result.T_skin_intact[-1] - result.T_skin_intact[0]:.2f}°C")
    print(f"Max hotspot diff: {np.max(result.hotspot_diff()):.2f}°C")

    # Plot results
    fig, axes = plt.subplots(2, 2, figsize=(12, 10))

    # Temperature time series
    ax = axes[0, 0]
    ax.plot(result.time_min, result.T_muscle, label='Muscle', linewidth=2)
    ax.plot(result.time_min, result.T_skin_intact, label='Skin (intact)', linewidth=2)
    ax.plot(result.time_min, result.T_skin_localized, label='Skin (localized)', linewidth=2, linestyle='--')
    ax.plot(result.time_min, result.T_liner_intact, label='Liner (intact)', linewidth=2)
    ax.plot(result.time_min, result.T_liner_localized, label='Liner (localized)', linewidth=2, linestyle='--')
    ax.plot(result.time_min, result.T_socket, label='Socket', linewidth=2)
    ax.set_xlabel('Time (min)')
    ax.set_ylabel('Temperature (°C)')
    ax.set_title('Temperature Time Series')
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)

    # Activity overlay
    ax2 = ax.twinx()
    ax2.plot(result.time_min, result.activity, 'k:', label='Activity', alpha=0.5)
    ax2.set_ylabel('Activity Level', color='k')
    ax2.set_ylim(-0.1, 1.1)

    # Hotspot differential
    ax = axes[0, 1]
    ax.plot(result.time_min, result.hotspot_diff(), 'r-', linewidth=2)
    ax.set_xlabel('Time (min)')
    ax.set_ylabel('ΔT (°C)')
    ax.set_title('Localized - Intact Skin Difference')
    ax.grid(True, alpha=0.3)

    # Skin-liner gradient
    ax = axes[1, 0]
    ax.plot(result.time_min, result.skin_liner_grad(), 'b-', linewidth=2)
    ax.set_xlabel('Time (min)')
    ax.set_ylabel('ΔT (°C)')
    ax.set_title('Skin - Liner Gradient (Intact)')
    ax.grid(True, alpha=0.3)

    # Mean temperatures
    ax = axes[1, 1]
    ax.plot(result.time_min, result.mean_skin(), label='Mean Skin', linewidth=2)
    ax.plot(result.time_min, result.mean_liner(), label='Mean Liner', linewidth=2)
    ax.plot(result.time_min, result.T_socket, label='Socket', linewidth=2)
    ax.set_xlabel('Time (min)')
    ax.set_ylabel('Temperature (°C)')
    ax.set_title('Area-Weighted Mean Temperatures')
    ax.legend()
    ax.grid(True, alpha=0.3)

    plt.tight_layout()

    # Save plot
    output_dir = Path("./example_output")
    output_dir.mkdir(exist_ok=True)
    plt.savefig(output_dir / "basic_simulation.png", dpi=150)
    print(f"\nPlot saved to {output_dir / 'basic_simulation.png'}")

    # Show key statistics
    print("\n--- Key Statistics ---")
    print(f"Walk phase (10-20 min) skin rise: {result.T_skin_intact[result.activity > 0.5].max() - result.T_skin_intact[result.activity == 0].max():.2f}°C")
    print(f"Recovery (20-35 min) skin change: {result.T_skin_intact[-1] - result.T_skin_intact[result.time_min >= 20][0]:.2f}°C")

    # Demonstrate different conditions
    print("\n" + "=" * 60)
    print("Comparing Conditions")
    print("=" * 60)

    conditions = ["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"]
    for cond in conditions:
        spec.condition = cond
        # Update params for condition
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
        print(f"{cond:25s}: Peak skin={np.max(result.T_skin_intact):.1f} degC, "
              f"dT={result.T_skin_intact[-1]-result.T_skin_intact[0]:+.2f} degC, "
              f"Max hotspot={np.max(result.hotspot_diff()):.2f} degC")


if __name__ == "__main__":
    main()