"""Verify particulate concentration unit compatibility."""

import builtins
from pathlib import Path
import runpy
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("modern", [False, True])
def test_density_unit_uses_available_home_assistant_constant(
    monkeypatch: pytest.MonkeyPatch, modern: bool
) -> None:
    """Support both the legacy constant and the newer density enum."""
    original_import = builtins.__import__
    expected = "modern-unit" if modern else "legacy-unit"
    constants = (
        SimpleNamespace(
            UnitOfDensity=SimpleNamespace(MICROGRAMS_PER_CUBIC_METER=expected)
        )
        if modern
        else SimpleNamespace(CONCENTRATION_MICROGRAMS_PER_CUBIC_METER=expected)
    )

    def fake_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "homeassistant.const":
            if any(not hasattr(constants, item) for item in fromlist):
                raise ImportError("constant not available")
            return constants
        return original_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    path = (
        Path(__file__).parent.parent
        / "custom_components"
        / "smartthinq_sensors"
        / "const.py"
    )
    module = runpy.run_path(str(path))

    assert module["CONCENTRATION_MICROGRAMS_PER_CUBIC_METER"] == expected


def test_particulate_sensor_units_match_compatibility_constant() -> None:
    """All particulate sensors use the unit selected for this HA version."""
    from homeassistant.components.sensor import SensorDeviceClass

    from custom_components.smartthinq_sensors.const import (
        CONCENTRATION_MICROGRAMS_PER_CUBIC_METER,
    )
    from custom_components.smartthinq_sensors.sensor import (
        AC_SENSORS,
        AIR_PURIFIER_SENSORS,
    )

    particle_classes = {
        SensorDeviceClass.PM1,
        SensorDeviceClass.PM10,
        SensorDeviceClass.PM25,
    }
    sensors = [
        sensor
        for sensor in (*AC_SENSORS, *AIR_PURIFIER_SENSORS)
        if sensor.device_class in particle_classes
    ]
    assert len(sensors) == 6
    assert all(
        sensor.native_unit_of_measurement == CONCENTRATION_MICROGRAMS_PER_CUBIC_METER
        for sensor in sensors
    )
