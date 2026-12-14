"""Named parameter presets.

The code defaults (``Geometry()``, ``ThermalParameters()``) are the calibrated
v0.3.0 basis and stay unchanged, so archived releases reproduce. The
**sourced** preset is the headline model basis (owner decision 2026-12-14):
the configuration of hypothesis G4c, central scenario, re-run on the verified
fat node in RS1 (docs/hypotheses/RS1_sourced_rerun.md). It is opt-in:

    from amputee_thermal_model.core.presets import sourced
    geometry, params = sourced()
    result = simulate_subject("S1", "healthy", geometry, liner, params, ...)

Every value below carries its source. ``SOURCED_PROVENANCE`` repeats them in a
machine-readable form.

Not part of the preset (they describe a session, not the limb):

* ``t_ambient`` and ``rh``: set them for the room.
* ``pre_ambient_c``: the room the person came from. The sourced results use
  23 °C for the Mathur sessions (warm start, hypothesis G3); leave it ``None``
  when the person has been in the test room long enough to equilibrate.
* Liner and socket: pass the ``LinerSpec`` (and ``socket_thickness``) in use.
"""

from __future__ import annotations

import math
from dataclasses import fields, replace

from .parameters import Geometry, ThermalParameters

# Limb composition: Sherk, Bemben & Bemben 2010, Arch Phys Med Rehabil 91:1077,
# Table 2 (pQCT, 7 transtibial limbs), cross-sectional areas in mm².
SHERK_MUSCLE_AREA_MM2 = 1621.3
SHERK_FAT_AREA_MM2 = 1862.9
SHERK_FAT_AREA_SD_MM2 = 1397.4
# Outer tissue radius: Bramley et al. 2021, Ann Biomed Eng 49:3176, Table 1
# (median maximum calf circumference 290 mm, radius 46.2 mm); 45 mm kept (G4).
SOURCED_OUTER_RADIUS_MM = 45.0
# Lower-leg skin thickness: Gulati et al. 2022, J Appl Physiol 133:288, Table 3.
SOURCED_SKIN_THICKNESS_MM = 2.5

SOURCED_PARAMETERS: dict[str, float] = {
    # Gulati 2022 resting perfusion relative to the model defaults: muscle
    # 0.68 (Table A1), lower-leg skin 0.73 (Table 3); hypothesis R1.
    "perfusion_scale": 0.7,
    # Dermis heat generation: IT'IS V5.0 "Skin"; Gulati 2022 Table A1 (G4c).
    "q_basal_skin_vol": 1827.0,
    # Arterial inflow cooling in a cold room: Bazett et al. 1948, central
    # values (hypothesis A1); acts only when pre_ambient_c is set.
    "arterial_cold_coeff": 0.15,
    "arterial_cold_tau_s": 1800.0,
    # Calibrated, not sourced: the G4c central refit on this basis, at its
    # upper bound (8x, Mortensen 2007 for the intact leg).
    "hyperemia_factor": 8.0,
}

SOURCED_PROVENANCE: dict[str, str] = {
    "r_muscle_out": "Sherk 2010 Table 2 muscle share inside the skin at 45 mm",
    "fat_thickness": "Sherk 2010 Table 2 fat area (central 1862.9 mm²)",
    "skin_thickness": "Gulati 2022 Table 3, lower leg (2.5 mm)",
    "perfusion_scale": "Gulati 2022 Table A1 muscle, Table 3 lower-leg skin (R1)",
    "q_basal_skin_vol": "IT'IS V5.0 skin; Gulati 2022 Table A1 dermis (G4c)",
    "arterial_cold_coeff": "Bazett 1948, central (A1)",
    "arterial_cold_tau_s": "Bazett 1948, central (A1)",
    "hyperemia_factor": "calibrated: G4c central refit, at the 8x bound",
}


def sourced_geometry(
    fat_area_mm2: float = SHERK_FAT_AREA_MM2,
    outer_radius_mm: float = SOURCED_OUTER_RADIUS_MM,
    skin_thickness_mm: float = SOURCED_SKIN_THICKNESS_MM,
    **overrides,
) -> Geometry:
    """Geometry with Sherk's muscle-to-fat share inside the skin.

    The outer tissue radius is fixed; the muscle and fat areas inside the skin
    are in the ratio of Sherk's means, so more fat means a smaller muscle core.
    Further ``Geometry`` fields (e.g. ``socket_thickness``) can be overridden.
    """
    if fat_area_mm2 < 0.0:
        raise ValueError("fat_area_mm2 must be non-negative")
    inner = outer_radius_mm - skin_thickness_mm
    if inner <= 0.0:
        raise ValueError("skin thicker than the outer tissue radius")
    r_m = inner * math.sqrt(SHERK_MUSCLE_AREA_MM2 / (SHERK_MUSCLE_AREA_MM2 + fat_area_mm2))
    return Geometry(
        r_muscle_out=r_m / 1000.0,
        fat_thickness=(inner - r_m) / 1000.0,
        skin_thickness=skin_thickness_mm / 1000.0,
        **overrides,
    )


def sourced_parameters(**overrides) -> ThermalParameters:
    """``ThermalParameters`` with the sourced values; keyword overrides win."""
    names = {f.name for f in fields(ThermalParameters)}
    unknown = set(overrides) - names
    if unknown:
        raise TypeError(f"unknown ThermalParameters field(s): {sorted(unknown)}")
    return replace(ThermalParameters(), **{**SOURCED_PARAMETERS, **overrides})


def sourced(**overrides) -> tuple[Geometry, ThermalParameters]:
    """The sourced basis as ``(geometry, params)``; overrides go to the params."""
    return sourced_geometry(), sourced_parameters(**overrides)


__all__ = [
    "SHERK_FAT_AREA_MM2",
    "SHERK_FAT_AREA_SD_MM2",
    "SHERK_MUSCLE_AREA_MM2",
    "SOURCED_OUTER_RADIUS_MM",
    "SOURCED_PARAMETERS",
    "SOURCED_PROVENANCE",
    "SOURCED_SKIN_THICKNESS_MM",
    "sourced",
    "sourced_geometry",
    "sourced_parameters",
]
