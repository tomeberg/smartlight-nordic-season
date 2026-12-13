"""Test SmartLight recovery synchronization."""

import asyncio
import unittest

from unittest.mock import call, patch

import test_coordinator

from homeassistant.exceptions import HomeAssistantError

from custom_components.nordic_season_smartlight.protocol import (
    SmartLightError,
)

BASE = (
    "custom_components.nordic_season_smartlight.coordinator"
)

RECOVERY_COMMANDS = [
    call.disable_timer(1),
    call.disable_timer(2),
    call.set_effect("Steady-on"),
    call.set_brightness(255),
]


class TestRecovery(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        await test_coordinator.TestCoordinator.asyncSetUp(self)

    async def asyncTearDown(self):
        await test_coordinator.TestCoordinator.asyncTearDown(self)

    def commands(self):
        return [
            item for item in self.client.mock_calls
            if item[0] != "identify"
        ]

    async def disconnect(self):
        c = self.coordinator

        await c.async_refresh()
        self.assertTrue(c.last_update_success)

        self.client.identify.side_effect = (
            SmartLightError("Network unavailable")
        )

        await c.async_refresh()

        self.assertFalse(c.last_update_success)
        self.assertTrue(c._recovery_pending)

        self.client.identify.side_effect = None
        self.client.reset_mock()

    async def test_normal_startup(self):
        c = self.coordinator

        await c.storage.async_save({
            "is_on": False,
            "brightness": 128,
            "effect": "Combination",
            "speed": 64,
        })

        await c._async_setup()
        await c.async_refresh()

        self.assertTrue(c.last_update_success)
        self.assertFalse(c._recovery_pending)
        self.assertFalse(c.is_on)
        self.assertEqual(c.brightness, 128)
        self.assertEqual(self.commands(), [])

    async def test_initial_connection_failure(self):
        c = self.coordinator

        self.client.identify.side_effect = (
            SmartLightError("Unavailable")
        )

        await c.async_refresh()

        self.assertFalse(c.last_update_success)
        self.assertFalse(c._recovery_pending)

        self.client.identify.side_effect = None

        await c.async_refresh()

        self.assertTrue(c.last_update_success)
        self.assertFalse(c._recovery_pending)
        self.assertEqual(self.commands(), [])

    async def test_disconnect_marks_recovery(self):
        await self.disconnect()

        self.assertTrue(
            self.coordinator._recovery_pending
        )

        self.assertEqual(self.commands(), [])

    async def test_complete_recovery(self):
        c = self.coordinator
        c.is_on = False
        c.speed = 64

        await self.disconnect()
        await c.async_refresh()

        self.assertEqual(
            self.commands(), RECOVERY_COMMANDS
        )

        self.assertTrue(c.last_update_success)
        self.assertFalse(c._recovery_pending)
        self.assertTrue(c.is_on)
        self.assertEqual(c.effect, "Steady-on")
        self.assertEqual(c.brightness, 255)
        self.assertEqual(c.speed, 64)

        self.assertEqual(
            await c.storage.async_load(),
            c._state_snapshot(),
        )

    async def test_recovery_runs_once(self):
        c = self.coordinator

        await self.disconnect()
        await c.async_refresh()

        for _ in range(5):
            await c.async_refresh()

        self.assertEqual(
            self.commands(), RECOVERY_COMMANDS
        )

    async def test_second_outage_triggers_recovery(self):
        c = self.coordinator

        await self.disconnect()
        await c.async_refresh()

        await self.disconnect()
        await c.async_refresh()

        self.assertEqual(
            self.commands(), RECOVERY_COMMANDS
        )

        self.assertFalse(c._recovery_pending)

    async def test_wrong_identity_blocks_recovery(self):
        c = self.coordinator

        await self.disconnect()

        self.client.identify.return_value = {
            "mac": "wrong",
            "name": "wrong",
        }

        await c.async_refresh()

        self.assertFalse(c.last_update_success)
        self.assertTrue(c._recovery_pending)
        self.assertEqual(self.commands(), [])

        self.client.identify.return_value = self.identity

        await c.async_refresh()

        self.assertTrue(c.last_update_success)

        self.assertEqual(
            self.commands(), RECOVERY_COMMANDS
        )

    async def test_timer_1_failure(self):
        c = self.coordinator

        await self.disconnect()

        self.client.disable_timer.side_effect = (
            SmartLightError("Missing ACK")
        )

        await c.async_refresh()

        self.assertEqual(
            self.commands(),
            [call.disable_timer(1)],
        )

        self.assertFalse(c.last_update_success)
        self.assertTrue(c._recovery_pending)

    async def test_timer_2_failure(self):
        c = self.coordinator

        await self.disconnect()

        async def disable(timer):
            if timer == 2:
                raise SmartLightError("Missing ACK")

        self.client.disable_timer.side_effect = disable

        await c.async_refresh()

        self.assertEqual(
            self.commands(),
            RECOVERY_COMMANDS[:2],
        )

        self.assertFalse(c.last_update_success)
        self.assertTrue(c._recovery_pending)

    async def test_effect_failure(self):
        c = self.coordinator
        c.is_on = False
        c.effect = "Combination"

        await self.disconnect()

        self.client.set_effect.side_effect = (
            SmartLightError("Missing ACK")
        )

        await c.async_refresh()

        self.assertEqual(
            self.commands(),
            RECOVERY_COMMANDS[:3],
        )

        self.assertIsNone(c.is_on)
        self.assertIsNone(c.effect)
        self.assertFalse(c.last_update_success)
        self.assertTrue(c._recovery_pending)

    async def test_brightness_failure(self):
        c = self.coordinator
        c.brightness = 128

        await self.disconnect()

        self.client.set_brightness.side_effect = (
            SmartLightError("Missing ACK")
        )

        await c.async_refresh()

        self.assertEqual(
            self.commands(), RECOVERY_COMMANDS
        )

        self.assertTrue(c.is_on)
        self.assertEqual(c.effect, "Steady-on")
        self.assertIsNone(c.brightness)
        self.assertFalse(c.last_update_success)
        self.assertTrue(c._recovery_pending)

        stored = await c.storage.async_load()

        self.assertTrue(stored["is_on"])
        self.assertEqual(stored["effect"], "Steady-on")
        self.assertIsNone(stored["brightness"])

    async def test_retry_delay_and_full_sequence(self):
        c = self.coordinator

        await self.disconnect()

        self.client.set_brightness.side_effect = (
            SmartLightError("Missing ACK")
        )

        with patch(BASE + ".monotonic", return_value=100):
            await c.async_refresh()

        self.assertEqual(c._recovery_retry_at, 130)
        self.assertTrue(c._recovery_pending)

        self.client.set_brightness.side_effect = None
        self.client.reset_mock()

        with patch(BASE + ".monotonic", return_value=129):
            await c.async_refresh()

        self.assertEqual(self.commands(), [])
        self.assertFalse(c.last_update_success)

        with patch(BASE + ".monotonic", return_value=130):
            await c.async_refresh()

        self.assertEqual(
            self.commands(), RECOVERY_COMMANDS
        )

        self.assertTrue(c.last_update_success)
        self.assertFalse(c._recovery_pending)

    async def test_manual_off_after_recovery(self):
        c = self.coordinator

        await self.disconnect()
        await c.async_turn_off()

        self.assertEqual(
            self.commands(),
            RECOVERY_COMMANDS + [call.turn_off()],
        )

        self.assertFalse(c.is_on)
        self.assertTrue(c.last_update_success)
        self.assertFalse(c._recovery_pending)

        await c.async_refresh()

        self.assertFalse(c.is_on)

        self.assertEqual(
            self.commands(),
            RECOVERY_COMMANDS + [call.turn_off()],
        )

    async def test_manual_brightness_after_recovery(self):
        c = self.coordinator

        await self.disconnect()

        await c.async_turn_on(
            brightness=64,
            effect="Combination",
        )

        self.assertEqual(
            self.commands(),
            RECOVERY_COMMANDS + [
                call.set_effect("Combination"),
                call.set_brightness(64),
            ],
        )

        self.assertTrue(c.is_on)
        self.assertEqual(c.brightness, 64)
        self.assertEqual(c.effect, "Combination")
        self.assertFalse(c._recovery_pending)

        await c.async_refresh()

        self.assertEqual(c.brightness, 64)
        self.assertEqual(c.effect, "Combination")

    async def test_cancelled_recovery(self):
        c = self.coordinator

        await self.disconnect()

        started = asyncio.Event()

        async def delayed_effect(effect):
            started.set()
            await asyncio.sleep(60)

        self.client.set_effect.side_effect = delayed_effect

        task = asyncio.create_task(c.async_refresh())

        try:
            await asyncio.wait_for(
                started.wait(), timeout=2
            )

            task.cancel()

            with self.assertRaises(asyncio.CancelledError):
                await task

            self.assertFalse(c._operation_lock.locked())
            self.assertTrue(c._recovery_pending)
            self.assertFalse(c._recovery_completed)
            self.assertIsNone(c.is_on)
            self.assertIsNone(c.effect)

        finally:
            if not task.done():
                task.cancel()

            await asyncio.gather(
                task, return_exceptions=True
            )

        self.client.set_effect.side_effect = None
        self.client.reset_mock()

        await asyncio.wait_for(
            c.async_turn_off(), timeout=2
        )

        self.assertEqual(
            self.commands(),
            RECOVERY_COMMANDS + [call.turn_off()],
        )

        self.assertFalse(c.is_on)
        self.assertFalse(c._recovery_pending)

    async def test_recovery_schedules_clock_sync(self):
        c = self.coordinator

        await self.disconnect()

        c._time_sync_pending = False

        await c.async_refresh()

        self.assertTrue(c._time_sync_pending)
        self.client.sync_time.assert_not_awaited()


if __name__ == "__main__":
    unittest.main(verbosity=2)
