"""Persistent state storage for Nordic Season SmartLight."""

import logging

from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .protocol import EFFECTS

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1


def empty_state():
    """Return an unknown initial state."""
    return {
        "is_on": None,
        "brightness": None,
        "effect": None,
        "speed": None,
    }


def validate_state(data):
    """Validate stored values independently."""
    state = empty_state()

    if not isinstance(data, dict):
        return state

    if type(data.get("is_on")) is bool:
        state["is_on"] = data["is_on"]

    for key in ("brightness", "speed"):
        value = data.get(key)

        if type(value) is int and 0 <= value <= 255:
            state[key] = value

    effect = data.get("effect")

    if isinstance(effect, str) and effect in EFFECTS:
        state["effect"] = effect

    return state


class SmartLightStorage:
    """Manage persistent acknowledged state."""

    def __init__(self, hass, entry_id):
        self._store = Store(
            hass,
            STORAGE_VERSION,
            f"{DOMAIN}.{entry_id}",
        )

    async def async_load(self):
        """Load and validate previously stored state."""
        try:
            data = await self._store.async_load()
        except Exception:
            _LOGGER.exception(
                "Unable to load stored SmartLight state"
            )
            return empty_state()

        return validate_state(data)

    async def async_save(self, state):
        """Save validated acknowledged state."""
        try:
            await self._store.async_save(
                validate_state(state)
            )
        except Exception:
            _LOGGER.exception(
                "Unable to save SmartLight state"
            )
            return False

        return True


    async def async_remove(self):
        """Remove persistent state."""
        await self._store.async_remove()
