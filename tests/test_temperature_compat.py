"""Tests for Home Assistant temperature and device-info compatibility."""

import asyncio
from types import MappingProxyType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from homeassistant.components.climate import ClimateEntity
from homeassistant.components.water_heater import (
    WaterHeaterEntity,
    WaterHeaterEntityFeature,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature

from custom_components.smartthinq_sensors import LGEDevice
from custom_components.smartthinq_sensors.binary_sensor import (
    LGEBinarySensor,
    ThinQBinarySensorEntityDescription,
)
from custom_components.smartthinq_sensors.climate import (
    REFRIGERATOR_CLIMATE,
    LGEACClimate,
    LGEClimate,
    LGERefrigeratorClimate,
)
from custom_components.smartthinq_sensors.const import DOMAIN
from custom_components.smartthinq_sensors.sensor import (
    LGESensor,
    ThinQSensorEntityDescription,
)
from custom_components.smartthinq_sensors.water_heater import (
    LGEACWaterHeater,
    LGEWaterHeater,
    LGEWHWaterHeater,
)
from custom_components.smartthinq_sensors.wideq import (
    AirConditionerFeatures,
    DeviceType,
    TemperatureUnit,
    WaterHeaterFeatures,
)


class TemperatureCompatibilityTests(unittest.TestCase):
    """Exercise native values and the legacy Home Assistant bridge."""

    def test_ac_and_water_heater_native_values_and_commands(self):
        """Read both units, preserve missing readings, and forward temperatures."""
        for cls, feature, current, target, setter in (
            (LGEACClimate, None, "current_temp", "target_temp", "set_target_temp"),
            (
                LGEWHWaterHeater,
                WaterHeaterFeatures.HOT_WATER_TEMP,
                None,
                "target_temp",
                "set_target_temp",
            ),
            (
                LGEACWaterHeater,
                AirConditionerFeatures.HOT_WATER_TEMP,
                None,
                "hot_water_target_temp",
                "set_hot_water_target_temp",
            ),
        ):
            for unit, expected in (
                (TemperatureUnit.CELSIUS, UnitOfTemperature.CELSIUS),
                (TemperatureUnit.FAHRENHEIT, UnitOfTemperature.FAHRENHEIT),
            ):
                with self.subTest(entity=cls.__name__, unit=unit):
                    entity = cls.__new__(cls)
                    state = SimpleNamespace(
                        current_temp=19,
                        target_temp=23,
                        hot_water_target_temp=23,
                        device_features={feature: 19} if feature else {},
                    )
                    entity._api = SimpleNamespace(state=state, async_set_updated=Mock())
                    entity._device = SimpleNamespace(
                        temperature_unit=unit, **{setter: AsyncMock()}
                    )
                    self.assertEqual(entity.native_temperature_unit, expected)
                    self.assertEqual(entity.native_current_temperature, 19)
                    self.assertEqual(entity.native_target_temperature, 23)
                    if not hasattr(
                        ClimateEntity if cls is LGEACClimate else WaterHeaterEntity,
                        "native_temperature_unit",
                    ):
                        self.assertEqual(entity.temperature_unit, expected)
                        self.assertEqual(entity.current_temperature, 19)
                        self.assertEqual(entity.target_temperature, 23)
                    if current:
                        setattr(state, current, None)
                    else:
                        state.device_features.clear()
                    setattr(state, target, None)
                    self.assertIsNone(entity.native_current_temperature)
                    self.assertIsNone(entity.native_target_temperature)
                    asyncio.run(entity.async_set_temperature(**{ATTR_TEMPERATURE: 25}))
                    getattr(entity._device, setter).assert_awaited_once_with(25)
                    entity._api.async_set_updated.assert_called_once_with()

    def test_refrigerator_native_values(self):
        """Preserve refrigerator unit selection and invalid or missing targets."""
        entity = LGERefrigeratorClimate.__new__(LGERefrigeratorClimate)
        entity._api = SimpleNamespace(state=None)
        entity._wrap_device = SimpleNamespace(temp_fridge="4")
        entity.entity_description = REFRIGERATOR_CLIMATE[0]
        self.assertEqual(entity.native_temperature_unit, UnitOfTemperature.CELSIUS)
        self.assertEqual(entity.native_target_temperature, 4)
        for value in (None, "invalid"):
            entity._wrap_device.temp_fridge = value
            self.assertIsNone(entity.native_target_temperature)
        if not hasattr(ClimateEntity, "native_temperature_unit"):
            self.assertIsNone(entity.current_temperature)
            self.assertIsNone(entity.target_temperature)

    def test_climate_display_unit_conversion(self):
        """Home Assistant displays climate readings in its configured units."""
        entity = LGEACClimate.__new__(LGEACClimate)
        entity.hass = SimpleNamespace(
            config=SimpleNamespace(
                units=SimpleNamespace(temperature_unit=UnitOfTemperature.FAHRENHEIT)
            )
        )
        entity._attr_precision = 1
        entity._attr_fan_modes = []
        entity._attr_swing_modes = None
        entity._attr_swing_horizontal_modes = None
        entity._preset_mode_lookup = {}
        entity._device = SimpleNamespace(temperature_unit=TemperatureUnit.CELSIUS)
        entity._api = SimpleNamespace(
            state=SimpleNamespace(current_temp=20, target_temp=25, device_features={})
        )
        self.assertEqual(entity.state_attributes["current_temperature"], 68)
        self.assertEqual(entity.state_attributes["temperature"], 77)

    def test_water_heater_display_and_service_unit_conversion(self):
        """Home Assistant displays and sends temperatures in the correct units."""
        entity = LGEWHWaterHeater.__new__(LGEWHWaterHeater)
        entity.hass = SimpleNamespace(
            config=SimpleNamespace(
                units=SimpleNamespace(temperature_unit=UnitOfTemperature.FAHRENHEIT)
            )
        )
        entity._attr_precision = 1
        entity._supported_features = WaterHeaterEntityFeature(0)
        entity._device = SimpleNamespace(
            temperature_unit=TemperatureUnit.CELSIUS, set_target_temp=AsyncMock()
        )
        entity._api = SimpleNamespace(
            state=SimpleNamespace(
                target_temp=25,
                device_features={WaterHeaterFeatures.HOT_WATER_TEMP: 20},
            ),
            async_set_updated=Mock(),
        )
        self.assertEqual(entity.state_attributes["current_temperature"], 68)
        self.assertEqual(entity.state_attributes["temperature"], 77)
        if hasattr(WaterHeaterEntity, "native_temperature_unit"):
            from homeassistant.components.water_heater.services import (
                _async_service_temperature_set as service,
            )
        else:
            from homeassistant.components.water_heater import (
                async_service_temperature_set as service,
            )
        asyncio.run(service(entity, SimpleNamespace(data={ATTR_TEMPERATURE: 77})))
        entity._device.set_target_temp.assert_awaited_once_with(25)

    def test_legacy_properties_are_only_defined_on_old_home_assistant(self):
        """Do not override deprecated properties when the native API exists."""
        for base, ha_base in (
            (LGEClimate, ClimateEntity),
            (LGEWaterHeater, WaterHeaterEntity),
        ):
            for name in (
                "temperature_unit",
                "current_temperature",
                "target_temperature",
            ):
                self.assertEqual(
                    name in base.__dict__,
                    not hasattr(ha_base, "native_temperature_unit"),
                )

    def test_device_info_is_constructed_with_optional_fields(self):
        """Do not mutate DeviceInfo, and preserve root and child metadata."""
        device = LGEDevice.__new__(LGEDevice)
        device._device_id = "id"
        device._name = "name"
        device._model = "model"
        device._type = DeviceType.AC
        device._mac = "aa:bb:cc:dd:ee:ff"
        device._firmware = "1.2"
        device._root_dev_id = None
        with patch(
            "custom_components.smartthinq_sensors.DeviceInfo",
            side_effect=lambda **kwargs: MappingProxyType(kwargs),
        ):
            info = device.device_info
            self.assertEqual(info["sw_version"], "1.2")
            self.assertEqual(info["connections"], {("mac", device._mac)})
            self.assertNotIn("via_device", info)
            device._root_dev_id = "root"
            device._firmware = None
            info = device.device_info
            self.assertEqual(info["via_device"], (DOMAIN, "root"))
            self.assertNotIn("sw_version", info)
            self.assertNotIn("connections", info)

    def test_description_name_sentinel(self):
        """Only unnamed descriptions without translation keys get fallback names."""
        api = SimpleNamespace(coordinator=None, unique_id="id", device_info={})
        for entity_cls, description_cls, module in (
            (LGESensor, ThinQSensorEntityDescription, "sensor"),
            (LGEBinarySensor, ThinQBinarySensorEntityDescription, "binary_sensor"),
        ):
            with patch(
                f"custom_components.smartthinq_sensors.{module}.get_entity_name",
                return_value="fallback",
            ) as get_name:
                entity = entity_cls(api, description_cls(key="test"))
                self.assertEqual(entity._attr_name, "fallback")
                get_name.assert_called_once()
                get_name.reset_mock()
                entity_cls(api, description_cls(key="test", name=None))
                entity_cls(api, description_cls(key="test", translation_key="test"))
                get_name.assert_not_called()


if __name__ == "__main__":
    unittest.main()
