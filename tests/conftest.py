"""Pytest configuration and fixtures."""

import numpy as np
import pytest

from amputee_thermal_model import (
    LINER_LIBRARY,
    ActivityProfile,
    Geometry,
    SubjectSpec,
    ThermalParameters,
    ThermalSimulator,
    VirtualSubjectGenerator,
)


@pytest.fixture(scope="session")
def default_geometry():
    """Default cylindrical geometry for testing."""
    return Geometry()


@pytest.fixture(scope="session")
def tapered_geometry():
    """Tapered (frustum) geometry for testing."""
    return Geometry(distal_taper_ratio=0.8)


@pytest.fixture(scope="session")
def silicone_liner():
    """Standard silicone liner."""
    return LINER_LIBRARY["silicone_standard"]


@pytest.fixture(scope="session")
def default_params():
    """Default thermal parameters."""
    return ThermalParameters()


@pytest.fixture(scope="session")
def cool_params():
    """Parameters for cool ambient (10°C)."""
    return ThermalParameters(t_ambient=10.0, rh=0.5)


@pytest.fixture(scope="session")
def warm_params():
    """Parameters for warm ambient (30°C)."""
    return ThermalParameters(t_ambient=30.0, rh=0.5)


@pytest.fixture(scope="session")
def high_rh_params():
    """Parameters for high humidity (85%)."""
    return ThermalParameters(t_ambient=25.0, rh=0.85)


@pytest.fixture(scope="session")
def default_activity():
    """Default rest-walk-rest activity profile."""
    return ActivityProfile.rest_walk_rest()


@pytest.fixture(scope="session")
def simulator():
    """Default thermal simulator."""
    return ThermalSimulator()


@pytest.fixture(scope="session")
def subject_generator():
    """Virtual subject generator with fixed seed."""
    return VirtualSubjectGenerator(seed=42)


@pytest.fixture(scope="session")
def healthy_subject(default_geometry, silicone_liner, default_params):
    """A healthy subject for testing."""
    return SubjectSpec(
        subject_id="TEST_HEALTHY",
        condition="healthy",
        geometry=default_geometry,
        liner=silicone_liner,
        params=default_params,
    )


@pytest.fixture(scope="session")
def hotspot_subject(default_geometry, silicone_liner):
    """A pre-ulcer hotspot subject for testing."""
    params = ThermalParameters(hotspot_heat_w=2.0)
    return SubjectSpec(
        subject_id="TEST_HOTSPOT",
        condition="pre_ulcer_hotspot",
        geometry=default_geometry,
        liner=silicone_liner,
        params=params,
    )


@pytest.fixture(scope="session")
def diabetic_subject(default_geometry, silicone_liner):
    """A diabetic/vascular subject for testing."""
    params = ThermalParameters(perfusion_scale=0.5)
    return SubjectSpec(
        subject_id="TEST_DIABETIC",
        condition="diabetic_vascular",
        geometry=default_geometry,
        liner=silicone_liner,
        params=params,
    )


@pytest.fixture(scope="session")
def simulated_result(simulator, healthy_subject):
    """A simulated result for testing."""
    return simulator.simulate(healthy_subject)


@pytest.fixture(scope="function")
def random_seed():
    """Set random seed for reproducibility."""
    np.random.seed(42)
    yield 42
