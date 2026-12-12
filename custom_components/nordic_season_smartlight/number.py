"""Number platform for Nordic Season SmartLight."""

from homeassistant.components.number import (
    NumberEntity,
    NumberMode,
)
from homeassistant.const import PERCENTAGE
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
)


async def async_setup_entry(
    hass, entry, async_add_entities
):
    """Set up SmartLight speed control."""
    coordinator = entry.runtime_data

    async_add_entities([
        SmartLightSpeedEntity(coordinator, entry)
    ])


class SmartLightSpeedEntity(
    CoordinatorEntity, NumberEntity
):
    """Control SmartLight effect speed."""

    _attr_has_entity_name = True
    _attr_translation_key = "speed"
    _attr_icon = "mdi:speedometer"
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_mode = NumberMode.SLIDER
    _attr_assumed_state = True

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)

        self._attr_unique_id = f"{entry.unique_id}_speed"
        self._attr_device_info = coordinator.device_info

    @property
    def native_value(self):
        """Return last acknowledged speed."""
        value = self.coordinator.speed

        if value is None:
            return None

        return round(value * 100 / 255)

    async def async_set_native_value(self, value):
        """Set effect speed."""
        speed = round(value * 255 / 100)

        await self.coordinator.async_set_speed(speed)
