"""Functional tests for SmartLight coordinator."""

import asyncio
import tempfile
import unittest

from types import SimpleNamespace
from unittest.mock import AsyncMock

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.nordic_season_smartlight.coordinator import (
    SmartLightCoordinator,
)
from custom_components.nordic_season_smartlight.protocol import (
    SmartLightError,
)


class TestCoordinator(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.hass = HomeAssistant(self.temp.name)

        self.identity = {
            "mac": "02:00:00:00:01",
            "name": "SmartLightTest",
        }

        self.entry = SimpleNamespace(
            title="Juletre",
            unique_id="smartlight_test",
            entry_id="smartlight_test",
            data={
                "host": "127.0.0.1",
                "port": 8899,
                "name": "Juletre",
                "device_mac": self.identity["mac"],
                "device_name": self.identity["name"],
            },
            async_on_unload=lambda callback: None,
        )

        self.coordinator = SmartLightCoordinator(
            self.hass, self.entry
        )

        self.client = AsyncMock()
        self.client.identify.return_value = self.identity
        self.coordinator.client = self.client

    async def asyncTearDown(self):
        await self.coordinator.async_shutdown()
        self.temp.cleanup()

    async def test_startup_unknown(self):
        c = self.coordinator
        self.assertIsNone(c.is_on)
        self.assertIsNone(c.brightness)
        self.assertIsNone(c.effect)
        self.assertIsNone(c.speed)

    async def test_poll_without_control(self):
        result = await self.coordinator._async_update_data()
        self.assertEqual(result, self.identity)
        self.client.set_effect.assert_not_awaited()
        self.client.set_brightness.assert_not_awaited()
        self.client.set_speed.assert_not_awaited()
        self.client.turn_off.assert_not_awaited()

    async def test_wrong_identity(self):
        self.client.identify.return_value = {
            "mac": "wrong",
            "name": "wrong",
        }

        with self.assertRaises(UpdateFailed):
            await self.coordinator._async_update_data()

    async def test_wrong_identity_blocks_control(self):
        self.client.identify.return_value = {
            "mac": self.identity["mac"],
            "name": "wrong",
        }

        with self.assertRaises(HomeAssistantError):
            await self.coordinator.async_turn_on()

        self.client.set_effect.assert_not_awaited()

    async def test_turn_on_default(self):
        await self.coordinator.async_turn_on()
        self.assertTrue(self.coordinator.is_on)
        self.assertEqual(
            self.coordinator.effect, "Steady-on"
        )
        self.client.set_effect.assert_awaited_once_with(
            "Steady-on"
        )

    async def test_effect_and_brightness(self):
        await self.coordinator.async_turn_on(
            brightness=128,
            effect="Fade-in/Fade-out",
        )
        self.assertTrue(self.coordinator.is_on)
        self.assertEqual(self.coordinator.brightness, 128)
        self.assertEqual(
            self.coordinator.effect, "Fade-in/Fade-out"
        )
        self.client.set_brightness.assert_awaited_once_with(
            128
        )

    async def test_turn_off_preserves_effect(self):
        await self.coordinator.async_turn_on(
            effect="Twinkle-Flash"
        )
        await self.coordinator.async_turn_off()

        self.assertFalse(self.coordinator.is_on)
        self.assertEqual(
            self.coordinator.effect, "Twinkle-Flash"
        )
        self.client.turn_off.assert_awaited_once()

    async def test_speed(self):
        await self.coordinator.async_turn_on()
        await self.coordinator.async_set_speed(128)

        self.assertEqual(self.coordinator.speed, 128)
        self.client.set_speed.assert_awaited_once_with(128)

    async def test_speed_blocked_when_off(self):
        await self.coordinator.async_turn_off()

        with self.assertRaises(HomeAssistantError):
            await self.coordinator.async_set_speed(128)

        self.client.set_speed.assert_not_awaited()

    async def test_partial_failure(self):
        self.client.set_brightness.side_effect = (
            SmartLightError("Missing ACK")
        )

        with self.assertRaises(HomeAssistantError):
            await self.coordinator.async_turn_on(
                brightness=100,
                effect="Combination",
            )

        self.assertTrue(self.coordinator.is_on)
        self.assertEqual(
            self.coordinator.effect, "Combination"
        )
        self.assertIsNone(self.coordinator.brightness)
        self.assertFalse(
            self.coordinator.last_update_success
        )

    async def test_concurrent_operations(self):
        events = []

        async def set_effect(effect):
            events.append("effect_start")
            await asyncio.sleep(0.05)
            events.append("effect_end")

        async def set_brightness(value):
            events.append("brightness")

        async def turn_off():
            events.append("off")

        self.client.set_effect.side_effect = set_effect
        self.client.set_brightness.side_effect = set_brightness
        self.client.turn_off.side_effect = turn_off

        await asyncio.gather(
            self.coordinator.async_turn_on(brightness=128),
            self.coordinator.async_turn_off(),
        )

        self.assertEqual(
            events,
            [
                "effect_start",
                "effect_end",
                "brightness",
                "off",
            ],
        )
        self.assertFalse(self.coordinator.is_on)

    async def test_cancel_releases_lock(self):
        started = asyncio.Event()

        async def delayed_effect(effect):
            started.set()
            await asyncio.sleep(10)

        self.client.set_effect.side_effect = delayed_effect

        task = asyncio.create_task(
            self.coordinator.async_turn_on()
        )

        await asyncio.wait_for(started.wait(), timeout=2)
        task.cancel()

        with self.assertRaises(asyncio.CancelledError):
            await task

        self.assertFalse(
            self.coordinator._operation_lock.locked()
        )
        self.assertIsNone(self.coordinator.is_on)

        await asyncio.wait_for(
            self.coordinator.async_turn_off(),
            timeout=2,
        )
        self.assertFalse(self.coordinator.is_on)

    async def test_network_recovery(self):
        c = self.coordinator

        self.client.identify.side_effect = (
            SmartLightError("Network unavailable")
        )

        await c.async_refresh()
        self.assertFalse(c.last_update_success)

        self.client.identify.side_effect = None

        await c.async_refresh()
        self.assertTrue(c.last_update_success)

        self.client.set_effect.assert_not_awaited()
        self.client.turn_off.assert_not_awaited()

    async def test_invalid_effect(self):
        with self.assertRaises(HomeAssistantError):
            await self.coordinator.async_turn_on(
                effect="Invalid"
            )

        self.client.set_effect.assert_not_awaited()

    async def test_invalid_brightness(self):
        for value in (-1, 256):
            with self.assertRaises(HomeAssistantError):
                await self.coordinator.async_turn_on(
                    brightness=value
                )

        self.client.set_effect.assert_not_awaited()
        self.client.set_brightness.assert_not_awaited()

    async def test_invalid_speed(self):
        await self.coordinator.async_turn_on()

        for value in (-1, 256):
            with self.assertRaises(HomeAssistantError):
                await self.coordinator.async_set_speed(
                    value
                )

        self.client.set_speed.assert_not_awaited()

    async def test_off_failure(self):
        await self.coordinator.async_turn_on()

        self.client.turn_off.side_effect = (
            SmartLightError("Missing ACK")
        )

        with self.assertRaises(HomeAssistantError):
            await self.coordinator.async_turn_off()

        self.assertTrue(self.coordinator.is_on)
        self.assertFalse(
            self.coordinator.last_update_success
        )

    async def test_speed_failure(self):
        await self.coordinator.async_turn_on()
        await self.coordinator.async_set_speed(128)

        self.client.set_speed.side_effect = (
            SmartLightError("Missing ACK")
        )

        with self.assertRaises(HomeAssistantError):
            await self.coordinator.async_set_speed(255)

        self.assertEqual(self.coordinator.speed, 128)
        self.assertTrue(self.coordinator.is_on)

    async def test_light_brightness_mapping(self):
        from custom_components.nordic_season_smartlight.light import (
            SmartLightEntity,
        )

        entity = SmartLightEntity(
            self.coordinator, self.entry
        )

        for ha_value, device_value in (
            (1, 0),
            (128, 128),
            (255, 255),
        ):
            await entity.async_turn_on(
                brightness=ha_value
            )

            self.assertEqual(
                self.coordinator.brightness,
                device_value
            )

            self.assertEqual(
                entity.brightness, ha_value
            )

        await entity.async_turn_on(brightness=0)
        self.assertFalse(self.coordinator.is_on)

    async def test_number_speed_mapping(self):
        from custom_components.nordic_season_smartlight.number import (
            SmartLightSpeedEntity,
        )

        entity = SmartLightSpeedEntity(
            self.coordinator, self.entry
        )

        await self.coordinator.async_turn_on()

        for percent, device_value in (
            (0, 0),
            (50, 128),
            (100, 255),
        ):
            await entity.async_set_native_value(percent)

            self.assertEqual(
                self.coordinator.speed,
                device_value
            )

            self.assertEqual(
                entity.native_value, percent
            )

    async def test_restore_without_commands(self):
        c = self.coordinator

        state = {
            "is_on": True,
            "brightness": 128,
            "effect": "Combination",
            "speed": 200,
        }

        await c.storage.async_save(state)
        await c._async_setup()

        self.assertEqual(c._state_snapshot(), state)

        self.client.set_effect.assert_not_awaited()
        self.client.set_brightness.assert_not_awaited()
        self.client.set_speed.assert_not_awaited()
        self.client.turn_off.assert_not_awaited()

    async def test_partial_failure_persisted(self):
        c = self.coordinator

        self.client.set_brightness.side_effect = (
            SmartLightError("Missing ACK")
        )

        with self.assertRaises(HomeAssistantError):
            await c.async_turn_on(
                brightness=128,
                effect="Combination",
            )

        stored = await c.storage.async_load()

        self.assertTrue(stored["is_on"])
        self.assertEqual(stored["effect"], "Combination")
        self.assertIsNone(stored["brightness"])

    async def test_unchanged_state_not_saved(self):
        c = self.coordinator
        c.storage.async_save = AsyncMock(return_value=True)

        await c.async_turn_off()
        await c.async_turn_off()

        c.storage.async_save.assert_awaited_once()

    async def test_failed_save_retried(self):
        c = self.coordinator

        c.storage.async_save = AsyncMock(
            side_effect=[False, True]
        )

        await c.async_turn_off()
        self.assertIsNone(c._last_saved_state)

        await c.async_turn_off()

        self.assertEqual(
            c.storage.async_save.await_count, 2
        )
        self.assertEqual(
            c._last_saved_state,
            c._state_snapshot(),
        )

    async def test_explicit_turn_on_always_sent(self):
        c = self.coordinator

        await c.async_turn_on()
        await c.async_turn_on()

        self.assertEqual(
            self.client.set_effect.await_count, 2
        )

    async def test_restored_on_state_sends_command(self):
        c = self.coordinator

        await c.storage.async_save({
            "is_on": True,
            "brightness": 128,
            "effect": "Twinkle-Flash",
            "speed": 200,
        })

        await c._async_setup()

        self.client.set_effect.assert_not_awaited()

        await c.async_turn_on()

        self.client.set_effect.assert_awaited_once_with(
            "Twinkle-Flash"
        )

    async def test_cancel_during_storage(self):
        c = self.coordinator
        started = asyncio.Event()

        async def delayed_save(state):
            started.set()
            await asyncio.sleep(10)
            return True

        c.storage.async_save = AsyncMock(
            side_effect=delayed_save
        )

        task = asyncio.create_task(
            c.async_turn_on()
        )

        await asyncio.wait_for(
            started.wait(), timeout=2
        )

        task.cancel()

        with self.assertRaises(asyncio.CancelledError):
            await task

        self.assertFalse(
            c._operation_lock.locked()
        )
        self.assertTrue(c.is_on)
        self.assertIsNone(c._last_saved_state)

        c.storage.async_save = AsyncMock(
            return_value=True
        )

        await asyncio.wait_for(
            c.async_turn_off(), timeout=2
        )

        self.assertFalse(c.is_on)

    async def test_cancelled_command_persisted(self):
        c = self.coordinator
        started = asyncio.Event()

        await c.async_turn_on(brightness=128)

        async def delayed_effect(effect):
            started.set()
            await asyncio.sleep(10)

        self.client.set_effect.side_effect = delayed_effect

        task = asyncio.create_task(
            c.async_turn_on(effect="Combination")
        )

        await asyncio.wait_for(
            started.wait(), timeout=2
        )

        task.cancel()

        with self.assertRaises(asyncio.CancelledError):
            await task

        stored = await c.storage.async_load()

        self.assertTrue(stored["is_on"])
        self.assertEqual(stored["brightness"], 128)
        self.assertEqual(stored["effect"], "Steady-on")
        self.assertIsNone(stored["speed"])

    async def test_successful_command_restores_availability(self):
        c = self.coordinator

        c.async_set_update_error(
            SmartLightError("Connection lost")
        )

        self.assertFalse(c.last_update_success)

        await c.async_turn_on()

        self.assertTrue(c.last_update_success)
        self.assertTrue(c.is_on)

    async def test_partial_command_failure_unavailable(self):
        c = self.coordinator

        c.async_set_update_error(
            SmartLightError("Connection lost")
        )

        self.client.set_brightness.side_effect = (
            SmartLightError("Missing ACK")
        )

        with self.assertRaises(HomeAssistantError):
            await c.async_turn_on(brightness=128)

        self.assertFalse(c.last_update_success)
        self.assertTrue(c.is_on)
        self.assertIsNone(c.brightness)

    async def test_non_integer_values_rejected(self):
        c = self.coordinator

        for value in (True, False, 12.5, "128"):
            with self.assertRaises(HomeAssistantError):
                await c.async_turn_on(brightness=value)

            with self.assertRaises(HomeAssistantError):
                await c.async_set_speed(value)

        self.client.identify.assert_not_awaited()
        self.client.set_effect.assert_not_awaited()
        self.client.set_brightness.assert_not_awaited()
        self.client.set_speed.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
