"""Coordinator for Nordic Season SmartLight."""

import asyncio
import logging
from datetime import timedelta

from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util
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
        self._time_sync_pending = True
        self._time_sync_unsub = None
        self._time_sync_tasks = set()
        self._last_time_sync_minute = None
        self._last_time_sync_attempt_minute = None
        self._time_sync_stopping = True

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
        """Check identity without changing lights or timers."""
        async with self._operation_lock:
            try:
                identity = await self._verify_identity()
                if not self.last_update_success:
                    self._time_sync_pending = True

                await self._async_save_state()

                self.last_exception = None
                return identity

            except SmartLightError as error:
                self._time_sync_pending = True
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
        """Verify identity before sending only the requested command."""
        try:
            await self._verify_identity()

        except SmartLightError as error:
            self._time_sync_pending = True
            self.async_set_update_error(error)

            raise HomeAssistantError(
                f"SmartLight identity check failed: {error}"
            ) from error

    def _mark_command_success(self):
        """Clear errors after acknowledged communication."""
        if not self.last_update_success:
            self._time_sync_pending = True

        self.last_update_success = True
        self.last_exception = None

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
            self._mark_command_success()

        except SmartLightError as error:
            self._time_sync_pending = True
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
                    await self._command(
                        self.client.set_effect, target_effect
                    )
                    self.is_on = True
                    self.effect = target_effect

                if brightness is not None:
                    await self._command(
                        self.client.set_brightness, brightness
                    )
                    self.brightness = brightness

            finally:
                self._publish_state()
                await self._async_save_state()


    async def async_turn_off(self):
        """Turn off without forgetting the selected effect."""
        async with self._operation_lock:
            try:
                await self._verify_before_command()

                await self._command(self.client.turn_off)
                self.is_on = False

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
            try:
                if self.is_on is not True:
                    raise HomeAssistantError(
                        "Turn on SmartLight before adjusting speed"
                    )

                await self._verify_before_command()
                await self._command(self.client.set_speed, speed)
                self.speed = speed

            finally:
                self._publish_state()
                await self._async_save_state()


    async def async_disable_timers(self):
        """Disable both internal timers."""
        async with self._operation_lock:
            try:
                await self._verify_before_command()

                succeeded = []
                failed = []
                last_error = None

                for timer in (1, 2):
                    try:
                        await self.client.disable_timer(timer)

                    except SmartLightError as error:
                        failed.append(timer)
                        last_error = error

                        _LOGGER.warning(
                            "Failed to disable SmartLight timer %s: %s",
                            timer,
                            error,
                        )

                    else:
                        succeeded.append(timer)

                if failed:
                    self._time_sync_pending = True
                    self.async_set_update_error(last_error)

                    raise HomeAssistantError(
                        "SmartLight timer disable incomplete. "
                        f"Acknowledged: {succeeded or 'none'}. "
                        f"Failed: {failed}"
                    )

                self._mark_command_success()

                _LOGGER.info(
                    "Both SmartLight timer disable commands acknowledged"
                )

            finally:
                self._publish_state()
                await self._async_save_state()


    def async_start_time_sync(self):
        """Schedule clock synchronization at second 30."""
        if self._time_sync_unsub is None:
            self._time_sync_stopping = False
            self._time_sync_unsub = async_track_time_change(
                self.hass,
                self._async_time_sync_tick,
                second=30,
            )

    async def async_stop_time_sync(self):
        """Stop listener and await active synchronization tasks."""
        self._time_sync_stopping = True

        if self._time_sync_unsub is not None:
            self._time_sync_unsub()
            self._time_sync_unsub = None

        current = asyncio.current_task()

        tasks = tuple(
            task for task in self._time_sync_tasks
            if task is not current
        )

        for task in tasks:
            task.cancel()

        if tasks:
            await asyncio.gather(
                *tasks, return_exceptions=True
            )

    async def async_shutdown(self):
        """Stop coordinator and clock synchronization."""
        await super().async_shutdown()
        await self.async_stop_time_sync()

    async def _async_time_sync_tick(self, now):
        """Track active clock synchronization."""
        if self._time_sync_stopping:
            return

        task = asyncio.current_task()
        self._time_sync_tasks.add(task)

        try:
            await self._async_run_time_sync(now)

        except asyncio.CancelledError:
            self._time_sync_pending = True
            raise

        finally:
            self._time_sync_tasks.discard(task)

    @staticmethod
    def _time_sync_minute_key(value):
        """Identify a minute, including daylight-saving transitions."""
        return (
            value.year,
            value.month,
            value.day,
            value.hour,
            value.minute,
            value.utcoffset(),
            value.fold,
        )

    async def _async_run_time_sync(self, scheduled_now=None):
        """Synchronize the clock when due."""
        if (
            self._time_sync_stopping
            or not self.last_update_success
        ):
            self._time_sync_pending = True
            return

        local_now = dt_util.now()

        if scheduled_now is None:
            scheduled_now = local_now

        scheduled_minute = self._time_sync_minute_key(
            scheduled_now
        )

        if not self._time_sync_pending and scheduled_now.minute % 10 != 0:
            return

        async with self._operation_lock:
            local_now = dt_util.now()

            if (
                self._time_sync_stopping
                or not self.last_update_success
            ):
                self._time_sync_pending = True
                return

            current_minute = self._time_sync_minute_key(
                local_now
            )

            if (
                current_minute == self._last_time_sync_minute
                or scheduled_minute == self._last_time_sync_minute
                or current_minute == self._last_time_sync_attempt_minute
                or scheduled_minute == self._last_time_sync_attempt_minute
            ):
                return

            if not self._time_sync_pending and scheduled_now.minute % 10 != 0:
                return

            if current_minute != scheduled_minute:
                self._time_sync_pending = True
                return

            if not 25 <= local_now.second <= 35:
                self._time_sync_pending = True
                return

            try:
                await self._verify_identity()

                local_now = dt_util.now()

                if self._time_sync_stopping:
                    self._time_sync_pending = True
                    return

                if (
                    self._time_sync_minute_key(local_now)
                    != scheduled_minute
                    or not 25 <= local_now.second <= 35
                ):
                    self._time_sync_pending = True
                    return

                self._last_time_sync_attempt_minute = scheduled_minute

                await self.client.sync_time(
                    local_now.hour,
                    local_now.minute,
                )

            except SmartLightError as error:
                self._time_sync_pending = True

                _LOGGER.warning(
                    "SmartLight clock synchronization failed: %s",
                    error,
                )
                return

            self._last_time_sync_minute = scheduled_minute
            self._time_sync_pending = False

            _LOGGER.debug(
                "SmartLight clock synchronization acknowledged: %s",
                local_now.strftime("%H:%M:%S"),
            )
