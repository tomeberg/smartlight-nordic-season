"""Test manual commands and availability handling."""

import unittest

from unittest.mock import call, patch

import test_coordinator

from homeassistant.exceptions import HomeAssistantError

from custom_components.nordic_season_smartlight.protocol import (
    SmartLightError,
)


class TestManualCommands(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        await test_coordinator.TestCoordinator.asyncSetUp(self)

    async def asyncTearDown(self):
        await test_coordinator.TestCoordinator.asyncTearDown(self)

    async def disconnect(self):
        c = self.coordinator

        await c.async_refresh()

        self.client.identify.side_effect = (
            SmartLightError("Network unavailable")
        )

        await c.async_refresh()

        self.assertFalse(c.last_update_success)

        self.client.identify.side_effect = None
        self.client.reset_mock()

    async def test_off_identity_failure_preserves_state(self):
        c = self.coordinator
        c.is_on = True
        c.brightness = 128
        c.effect = "Combination"
        c.speed = 64

        before = c._state_snapshot()

        self.client.identify.side_effect = (
            SmartLightError("Identity unavailable")
        )

        with self.assertRaisesRegex(
            HomeAssistantError, "identity check failed"
        ):
            await c.async_turn_off()

        self.assertEqual(c._state_snapshot(), before)
        self.assertFalse(c.last_update_success)
        self.client.turn_off.assert_not_awaited()

    async def test_speed_identity_failure_preserves_state(self):
        c = self.coordinator
        c.is_on = True
        c.speed = 64

        self.client.identify.side_effect = (
            SmartLightError("Identity unavailable")
        )

        with self.assertRaisesRegex(
            HomeAssistantError, "identity check failed"
        ):
            await c.async_set_speed(128)

        self.assertEqual(c.speed, 64)
        self.assertFalse(c.last_update_success)
        self.client.set_speed.assert_not_awaited()

    async def test_off_after_outage_does_not_depend_on_timers(self):
        c = self.coordinator
        c.is_on = True
        await self.disconnect()
        self.client.disable_timer.side_effect = SmartLightError("Missing ACK")
        await c.async_turn_off()
        self.assertEqual(self.client.mock_calls, [call.identify(), call.turn_off()])
        self.assertFalse(c.is_on)
        self.assertTrue(c.last_update_success)

    async def test_speed_after_outage_cannot_turn_on_light(self):
        c = self.coordinator
        c.is_on = False
        await self.disconnect()
        with self.assertRaises(HomeAssistantError):
            await c.async_set_speed(128)
        self.assertEqual(self.client.mock_calls, [])
        self.assertFalse(c.is_on)

    async def test_speed_after_recovery_checks_identity_once(self):
        c = self.coordinator
        c.is_on = True

        await self.disconnect()
        await c.async_set_speed(128)

        self.client.identify.assert_awaited_once()
        self.client.set_speed.assert_awaited_once_with(128)

        self.assertTrue(c.is_on)
        self.assertEqual(c.speed, 128)
        self.assertTrue(c.last_update_success)

    async def test_timer_button_restores_availability(self):
        c = self.coordinator

        await self.disconnect()

        with patch.object(
            c, "async_update_listeners"
        ) as publish:
            await c.async_disable_timers()

            publish.assert_called()

        self.assertTrue(c.last_update_success)
        self.assertIsNone(c.last_exception)
        self.assertIsNone(c.is_on)
        self.assertIsNone(c.brightness)
        self.assertIsNone(c.effect)
        self.assertEqual(self.client.mock_calls, [
            call.identify(), call.disable_timer(1), call.disable_timer(2)
        ])

    async def test_timer_button_partial_failure(self):
        c = self.coordinator
        c.is_on = False
        c.brightness = 128

        await c.async_refresh()

        before = c._state_snapshot()

        async def disable(timer):
            if timer == 1:
                raise SmartLightError("Missing ACK")

        self.client.disable_timer.side_effect = disable

        with self.assertRaisesRegex(
            HomeAssistantError, "timer disable incomplete"
        ):
            await c.async_disable_timers()

        self.assertEqual(
            self.client.disable_timer.await_args_list,
            [call(1), call(2)],
        )

        self.assertFalse(c.last_update_success)
        self.assertIsNotNone(c.last_exception)
        self.assertEqual(c._state_snapshot(), before)

        self.client.reset_mock()
        await c.async_refresh()
        self.assertEqual(self.client.mock_calls, [call.identify()])
        self.assertTrue(c.last_update_success)

    async def test_successful_command_clears_error(self):
        c = self.coordinator

        await self.disconnect()

        self.assertIsNotNone(c.last_exception)

        await c.async_turn_off()

        self.assertTrue(c.last_update_success)
        self.assertIsNone(c.last_exception)
        self.assertFalse(c.is_on)

    async def test_successful_poll_clears_error(self):
        c = self.coordinator

        await self.disconnect()

        self.assertIsNotNone(c.last_exception)

        await c.async_refresh()

        self.assertTrue(c.last_update_success)
        self.assertIsNone(c.last_exception)


if __name__ == "__main__":
    unittest.main(verbosity=2)
