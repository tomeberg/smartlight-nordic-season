"""Coordinator for Nordic Season SmartLight."""

import asyncio
import logging
from datetime import timedelta

from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .const import (
    DOMAIN,
    POLL_INTERVAL,
    DEFAULT_EFFECT,
)
from .protocol import (
    SmartLightClient,
    SmartLightError,
    EFFECTS,
)

from .storage import SmartLightStorage

_LOGGER = logging.getLogger(__name__)


class SmartLightCoordinator(DataUpdateCoordinator):
    """Manage SmartLight communication and state."""

    def __init__(self, hass, entry):
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=entry.title,
            update_interval=timedelta(
                seconds=POLL_INTERVAL
            ),
        )

        self.entry = entry
        self.storage = SmartLightStorage(
            hass, entry.entry_id
        )
        self._last_saved_state = None

        self.client = SmartLightClient(
            entry.data[CONF_HOST],
            entry.data[CONF_PORT],
        )

        self._operation_lock = asyncio.Lock()

        self.is_on = None
        self.brightness = None
        self.effect = None
        self.speed = None

        self.device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name=entry.data[CONF_NAME],
            manufacturer="Nordic Season",
            model="SmartLight",
        )

    async def _async_setup(self):
        """Restore last acknowledged state without controlling the device."""
        async with self._operation_lock:
            state = await self.storage.async_load()

            self.is_on = state["is_on"]
            self.brightness = state["brightness"]
            self.effect = state["effect"]
            self.speed = state["speed"]

            self._last_saved_state = self._state_snapshot()

            _LOGGER.debug(
                "Restored assumed SmartLight state: %s",
                self._last_saved_state,
            )

    async def _async_update_data(self):
        """Check availability without changing the lights."""
        async with self._operation_lock:
            try:
                return await self._verify_identity()

            except SmartLightError as error:
                raise UpdateFailed(str(error)) from error

    async def _verify_identity(self):
        """Verify that the expected device is connected."""
        identity = await self.client.identify()

        for field in ("mac", "name"):
            actual = identity[field].strip().lower()
            expected = self.entry.data[
                f"device_{field}"
            ].strip().lower()

            if not actual or actual != expected:
                raise SmartLightError(
                    f"Device identity mismatch: {field}"
                )

        return identity

    async def _verify_before_command(self):
        """Prevent commands to an unexpected device."""
        try:
            await self._verify_identity()
        except SmartLightError as error:
            self.async_set_update_error(error)
            raise HomeAssistantError(
                f"SmartLight identity check failed: {error}"
            ) from error

    def _state_snapshot(self):
        """Return current acknowledged state."""
        return {
            "is_on": self.is_on,
            "brightness": self.brightness,
            "effect": self.effect,
            "speed": self.speed,
        }

    async def _async_save_state(self):
        """Persist changed state."""
        state = self._state_snapshot()

        if state == self._last_saved_state:
            return

        if await self.storage.async_save(state):
            self._last_saved_state = state

    def _publish_state(self):
        """Notify entities without resetting polling."""
        self.async_update_listeners()

    async def _command(self, function, *args):
        """Execute a command and handle communication errors."""
        try:
            await function(*args)

            if not self.last_update_success:
                self.last_update_success = True

        except asyncio.CancelledError:
            self.is_on = None
            self.brightness = None
            self.effect = None
            self.speed = None
            self._publish_state()
            raise

        except SmartLightError as error:
            self.async_set_update_error(error)

            raise HomeAssistantError(
                f"SmartLight command failed: {error}"
            ) from error

    async def async_turn_on(
        self, brightness=None, effect=None
    ):
        """Turn on or adjust the lights."""

        if effect is not None and effect not in EFFECTS:
            raise HomeAssistantError(
                f"Unsupported effect: {effect}"
            )

        if brightness is not None and (
            type(brightness) is not int
            or not 0 <= brightness <= 255
        ):
            raise HomeAssistantError(
                "Brightness outside allowed range"
            )

        async with self._operation_lock:
            try:
                await self._verify_before_command()

                target_effect = (
                    effect or self.effect or DEFAULT_EFFECT
                )

                # The device has no readable light state.
                # Always send explicit turn-on commands.
                if target_effect in EFFECTS:
                    try:
                        await self._command(
                            self.client.set_effect,
                            target_effect,
                        )
                    except HomeAssistantError:
                        self.is_on = None
                        self.effect = None
                        raise

                    self.is_on = True
                    self.effect = target_effect

                if brightness is not None:
                    try:
                        await self._command(
                            self.client.set_brightness,
                            brightness,
                        )
                    except HomeAssistantError:
                        self.brightness = None
                        raise

                    self.brightness = brightness

            finally:
                self._publish_state()
                await self._async_save_state()

    async def async_turn_off(self):
        """Turn off without forgetting the selected effect."""
        async with self._operation_lock:
            try:
                await self._verify_before_command()

                await self._command(
                    self.client.turn_off
                )
                self.is_on = False

            except HomeAssistantError:
                self.is_on = None
                raise

            finally:
                self._publish_state()
                await self._async_save_state()

    async def async_set_speed(self, speed):
        """Adjust effect speed without switching on."""

        if type(speed) is not int or not 0 <= speed <= 255:
            raise HomeAssistantError(
                "Speed outside allowed range"
            )

        async with self._operation_lock:
            if self.is_on is not True:
                raise HomeAssistantError(
                    "Turn on SmartLight before adjusting speed"
                )

            try:
                await self._verify_before_command()

                await self._command(
                    self.client.set_speed,
                    speed,
                )
                self.speed = speed

            except HomeAssistantError:
                self.speed = None
                raise

            finally:
                self._publish_state()
                await self._async_save_state()
