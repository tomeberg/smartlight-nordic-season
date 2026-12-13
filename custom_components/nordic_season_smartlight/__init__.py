"""Nordic Season SmartLight integration."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import SmartLightCoordinator
from .storage import SmartLightStorage

PLATFORMS = [
    Platform.LIGHT,
    Platform.NUMBER, Platform.BUTTON,
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> bool:
    """Set up Nordic Season SmartLight."""

    coordinator = SmartLightCoordinator(hass, entry)

    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(
        entry, PLATFORMS
    )

    coordinator.async_start_time_sync()

    return True


async def async_unload_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> bool:
    """Unload Nordic Season SmartLight."""

    unload_ok = await hass.config_entries.async_unload_platforms(
        entry, PLATFORMS
    )

    if unload_ok:
        await entry.runtime_data.async_stop_time_sync()

    return unload_ok


async def async_remove_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> None:
    """Remove stored state when the integration is deleted."""
    storage = SmartLightStorage(hass, entry.entry_id)
    await storage.async_remove()
