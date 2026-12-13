"""Button entities for Nordic Season SmartLight."""

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up SmartLight buttons."""
    async_add_entities([
        SmartLightDisableTimersButton(entry.runtime_data)
    ])


class SmartLightDisableTimersButton(
    CoordinatorEntity, ButtonEntity
):
    """Disable both internal SmartLight timers."""

    _attr_has_entity_name = True
    _attr_translation_key = "disable_internal_timers"
    _attr_icon = "mdi:timer-off"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator):
        super().__init__(coordinator)

        self._attr_unique_id = (
            f"{coordinator.entry.unique_id}_disable_internal_timers"
        )
        self._attr_device_info = coordinator.device_info

    async def async_press(self):
        """Disable both internal timers."""
        await self.coordinator.async_disable_timers()
