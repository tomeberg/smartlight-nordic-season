"""Test persistent state during communication and storage failures."""

import asyncio
import unittest

from unittest.mock import AsyncMock, call, patch

import test_coordinator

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


class TestStorageRecovery(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        await test_coordinator.TestCoordinator.asyncSetUp(self)

        self.real_save = self.coordinator.storage.async_save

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

        self.client.identify.side_effect = (
            SmartLightError("Network unavailable")
        )

        await c.async_refresh()

        self.assertFalse(c.last_update_success)
        self.assertTrue(c._recovery_pending)

        self.client.identify.side_effect = None
        self.client.reset_mock()

    def fail_storage(self):
        self.coordinator.storage.async_save = AsyncMock(
            return_value=False
        )

    def restore_storage(self):
        self.coordinator.storage.async_save = AsyncMock(
            side_effect=self.real_save
        )

    async def test_polling_retries_failed_storage(self):
        c = self.coordinator

        await c.async_turn_off()
        previous = dict(c._last_saved_state)

        self.fail_storage()

        await c.async_turn_on(
            brightness=128,
            effect="Combination",
        )

        self.assertTrue(c.last_update_success)
        self.assertFalse(c._recovery_pending)
        self.assertEqual(c._last_saved_state, previous)

        self.restore_storage()
        self.client.reset_mock()

        await c.async_refresh()

        c.storage.async_save.assert_awaited_once_with(
            c._state_snapshot()
        )

        self.assertEqual(self.commands(), [])
        self.assertEqual(
            await c.storage.async_load(),
            c._state_snapshot(),
        )

        await c.async_refresh()

        c.storage.async_save.assert_awaited_once()

    async def test_latest_state_wins_after_storage_failures(self):
        c = self.coordinator

        await c.async_turn_on(
            brightness=64,
            effect="Combination",
        )

        previous = dict(c._last_saved_state)

        self.fail_storage()

        await c.async_turn_on(
            brightness=255,
            effect="Steady-on",
        )

        await c.async_set_speed(100)
        await c.async_turn_off()

        self.assertEqual(c._last_saved_state, previous)
        self.assertFalse(c.is_on)

        self.restore_storage()
        self.client.reset_mock()

        await c.async_refresh()

        expected = {
            "is_on": False,
            "brightness": 255,
            "effect": "Steady-on",
            "speed": 100,
        }

        self.assertEqual(
            await c.storage.async_load(),
            expected,
        )

        self.assertEqual(c._last_saved_state, expected)
        self.assertEqual(self.commands(), [])

        c.storage.async_save.assert_awaited_once_with(
            expected
        )

    async def test_recovery_completes_despite_storage_failure(self):
        c = self.coordinator

        await c.async_turn_off()
        previous = dict(c._last_saved_state)

        await self.disconnect()
        self.fail_storage()

        await c.async_refresh()

        self.assertEqual(
            self.commands(), RECOVERY_COMMANDS
        )

        self.assertTrue(c.last_update_success)
        self.assertFalse(c._recovery_pending)
        self.assertTrue(c._time_sync_pending)

        self.assertTrue(c.is_on)
        self.assertEqual(c.effect, "Steady-on")
        self.assertEqual(c.brightness, 255)

        self.assertEqual(c._last_saved_state, previous)
        self.assertEqual(
            await c.storage.async_load(), previous
        )

        self.assertFalse(c._operation_lock.locked())

    async def test_storage_failure_does_not_repeat_recovery(self):
        c = self.coordinator

        await c.async_turn_off()
        await self.disconnect()

        self.fail_storage()

        await c.async_refresh()

        for _ in range(3):
            await c.async_refresh()

        self.assertEqual(
            self.commands(), RECOVERY_COMMANDS
        )

        self.assertTrue(c.last_update_success)
        self.assertFalse(c._recovery_pending)

        self.restore_storage()

        await c.async_refresh()

        self.assertEqual(
            self.commands(), RECOVERY_COMMANDS
        )

        self.assertEqual(
            await c.storage.async_load(),
            c._state_snapshot(),
        )

        self.assertEqual(
            c._last_saved_state,
            c._state_snapshot(),
        )

        c.storage.async_save.assert_awaited_once()

    async def test_partial_recovery_and_storage_failure(self):
        c = self.coordinator

        await c.async_turn_on(
            brightness=128,
            effect="Combination",
        )

        previous = dict(c._last_saved_state)

        await self.disconnect()
        self.fail_storage()

        self.client.set_brightness.side_effect = (
            SmartLightError("Missing ACK")
        )

        with patch(BASE + ".monotonic", return_value=100):
            await c.async_refresh()

        self.assertTrue(c.is_on)
        self.assertEqual(c.effect, "Steady-on")
        self.assertIsNone(c.brightness)

        self.assertFalse(c.last_update_success)
        self.assertTrue(c._recovery_pending)
        self.assertEqual(c._recovery_retry_at, 130)

        self.assertEqual(c._last_saved_state, previous)

        self.assertEqual(
            await c.storage.async_load(), previous
        )

        self.assertFalse(c._operation_lock.locked())

        self.restore_storage()
        self.client.set_brightness.side_effect = None
        self.client.reset_mock()

        with patch(BASE + ".monotonic", return_value=130):
            await c.async_refresh()

        self.assertEqual(
            self.commands(), RECOVERY_COMMANDS
        )

        self.assertTrue(c.last_update_success)
        self.assertFalse(c._recovery_pending)
        self.assertEqual(c.brightness, 255)

        self.assertEqual(
            await c.storage.async_load(),
            c._state_snapshot(),
        )

    async def test_cancelled_storage_after_complete_recovery(self):
        c = self.coordinator

        await c.async_turn_off()
        previous = dict(c._last_saved_state)

        await self.disconnect()

        started = asyncio.Event()

        async def delayed_save(state):
            started.set()
            await asyncio.Event().wait()

        c.storage.async_save = AsyncMock(
            side_effect=delayed_save
        )

        task = asyncio.create_task(c.async_refresh())

        try:
            await asyncio.wait_for(
                started.wait(), timeout=2
            )

            self.assertEqual(
                self.commands(), RECOVERY_COMMANDS
            )

            task.cancel()

            with self.assertRaises(asyncio.CancelledError):
                await task

        finally:
            if not task.done():
                task.cancel()

            await asyncio.gather(
                task, return_exceptions=True
            )

        self.assertFalse(c._operation_lock.locked())
        self.assertFalse(c._recovery_pending)

        self.assertTrue(c.is_on)
        self.assertEqual(c.effect, "Steady-on")
        self.assertEqual(c.brightness, 255)

        self.assertEqual(c._last_saved_state, previous)

        self.restore_storage()

        await c.async_refresh()

        self.assertEqual(
            self.commands(), RECOVERY_COMMANDS
        )

        self.assertTrue(c.last_update_success)

        self.assertEqual(
            await c.storage.async_load(),
            c._state_snapshot(),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
