"""Session noise keys: integer and float temperatures give the same stream (#83)."""

import zlib

import numpy as np

from amputee_thermal_model.data.sensors import session_rng


def _old_rng(seed, *keys):
    """session_rng as it was in v0.4.0."""
    tag = zlib.crc32("|".join(str(k) for k in keys).encode())
    return np.random.default_rng([int(seed), tag])


def _draws(rng, n=5):
    return rng.normal(size=n)


def test_integer_and_float_temperatures_agree():
    a = _draws(session_rng(42, "HEA_000", 20, 0.6))
    b = _draws(session_rng(42, "HEA_000", 20.0, 0.6))
    c = _draws(session_rng(42, "HEA_000", np.float64(20.0), np.float64(0.6)))
    np.testing.assert_array_equal(a, b)
    np.testing.assert_array_equal(b, c)


def test_float_keys_unchanged_from_v040():
    """Every dataset made with float temperatures keeps its sensor noise."""
    for t, rh in [(10.0, 0.35), (20.0, 0.6), (25.0, 0.85), (30.0, 0.6), (22.5, 0.5)]:
        new = _draws(session_rng(42, "PRE_003", t, rh))
        old = _draws(_old_rng(42, "PRE_003", t, rh))
        np.testing.assert_array_equal(new, old)


def test_string_keys_unchanged():
    np.testing.assert_array_equal(_draws(session_rng(7, "s", "a")), _draws(_old_rng(7, "s", "a")))


def test_different_temperatures_still_differ():
    a = _draws(session_rng(42, "s", 20, 0.6))
    b = _draws(session_rng(42, "s", 21, 0.6))
    assert not np.array_equal(a, b)
