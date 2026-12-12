"""Light platform for Nordic Season SmartLight."""

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_EFFECT,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
)

from .protocol import EFFECTS


async def async_setup_entry(
    hass, entry, async_add_entities
):
    """Set up the SmartLight light entity."""
    coordinator = entry.runtime_data
    async_add_entities([
        SmartLightEntity(coordinator, entry)
    ])


class SmartLightEntity(CoordinatorEntity, LightEntity):
    """Representation of a Nordic Season SmartLight."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_icon = "mdi:pine-tree"
    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}
    _attr_supported_features = LightEntityFeature.EFFECT
    _attr_effect_list = list(EFFECTS)
    _attr_assumed_state = True

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)

        self._attr_unique_id = f"{entry.unique_id}_light"
        self._attr_device_info = coordinator.device_info

    @property
    def is_on(self):
        """Return last acknowledged power state."""
        return self.coordinator.is_on

    @property
    def brightness(self):
        """Return brightness on the HA scale."""
        value = self.coordinator.brightness

        if value is None:
            return None

        return 1 + round(value * 254 / 255)

    @property
    def effect(self):
        """Return last acknowledged effect."""
        return self.coordinator.effect

    async def async_turn_on(self, **kwargs):
        """Turn on or adjust the SmartLight."""
        brightness = kwargs.get(ATTR_BRIGHTNESS)
        effect = kwargs.get(ATTR_EFFECT)

        if brightness == 0:
            await self.coordinator.async_turn_off()
            return

        if brightness is not None:
            brightness = round(
                (brightness - 1) * 255 / 254
            )

        await self.coordinator.async_turn_on(
            brightness=brightness,
            effect=effect,
        )

    async def async_turn_off(self, **kwargs):
        """Turn off the SmartLight."""
        await self.coordinator.async_turn_off()
