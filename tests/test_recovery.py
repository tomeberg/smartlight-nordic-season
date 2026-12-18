"""Test SmartLight passive reconnection."""

import asyncio
import unittest

from unittest.mock import call

import test_coordinator

from homeassistant.exceptions import HomeAssistantError

from custom_components.nordic_season_smartlight.protocol import (
    SmartLightError,
)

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

        self.client.identify.side_effect = None

        await c.async_refresh()

        self.assertTrue(c.last_update_success)
        self.assertEqual(self.commands(), [])

    async def test_outages_preserve_off_state_and_settings(self):
        c = self.coordinator
        await c.async_turn_on(effect="Combination", brightness=81)
        await c.async_set_speed(50)
        await c.async_turn_off()
        before = c._state_snapshot()
        for _ in range(2):
            await self.disconnect()
            await c.async_refresh()
            await c.async_refresh()
            self.assertTrue(c.last_update_success)
            self.assertEqual(self.client.mock_calls, [call.identify()] * 2)
            self.assertEqual(c._state_snapshot(), before)
            self.assertEqual(await c.storage.async_load(), before)

    async def test_wrong_identity_cannot_trigger_a_timer_write(self):
        c = self.coordinator
        await self.disconnect()
        self.client.identify.return_value = dict(self.identity, mac="wrong")
        await c.async_refresh()
        with self.assertRaises(HomeAssistantError):
            await c.async_disable_timers()
        self.assertFalse(c.last_update_success)
        self.client.identify.return_value = self.identity
        await c.async_refresh()
        self.assertTrue(c.last_update_success)
        self.assertEqual(self.commands(), [])

    async def test_manual_brightness_uses_previous_effect(self):
        c = self.coordinator
        await c.async_turn_on(effect="Combination", brightness=61)
        await self.disconnect()
        await c.async_turn_on(brightness=90)
        self.assertEqual(self.client.mock_calls, [
            call.identify(), call.set_effect("Combination"), call.set_brightness(90)
        ])
        self.assertEqual(c.brightness, 90)

    async def test_missing_ack_does_not_replay_or_erase_effect(self):
        c = self.coordinator
        await c.async_turn_on(effect="Combination", brightness=88)
        await c.async_turn_off()
        before = c._state_snapshot()
        self.client.set_effect.side_effect = SmartLightError("No ACK")
        with self.assertRaises(HomeAssistantError):
            await c.async_turn_on(effect="Steady-on")
        self.assertFalse(c.last_update_success)
        self.client.reset_mock()
        await c.async_refresh()
        self.assertTrue(c.last_update_success)
        self.assertEqual(self.client.mock_calls, [call.identify()])
        self.assertEqual(c._state_snapshot(), before)
        self.assertEqual(await c.storage.async_load(), before)

    async def test_partial_ack_updates_only_confirmed_fields(self):
        c = self.coordinator
        await c.async_turn_on(brightness=70)
        self.client.set_brightness.side_effect = SmartLightError("No ACK")
        with self.assertRaises(HomeAssistantError):
            await c.async_turn_on(effect="Combination", brightness=150)
        self.client.reset_mock()
        await c.async_refresh()
        self.assertEqual(self.commands(), [])
        self.assertEqual(c.effect, "Combination")
        self.assertEqual(c.brightness, 70)
        self.assertEqual(await c.storage.async_load(), c._state_snapshot())

    async def test_cancelled_reconnect_is_passive(self):
        c = self.coordinator
        await c.async_turn_off()
        await self.disconnect()
        self.client.identify.side_effect = asyncio.CancelledError()
        with self.assertRaises(asyncio.CancelledError):
            await c._async_update_data()
        self.assertFalse(c._operation_lock.locked())
        self.client.identify.side_effect = None
        await c.async_refresh()
        self.assertTrue(c.last_update_success)
        self.assertFalse(c.is_on)
        self.assertEqual(self.commands(), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
