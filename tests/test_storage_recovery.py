"""Test persistent state during communication and storage failures."""

import asyncio
import unittest

from unittest.mock import AsyncMock

import test_coordinator

from custom_components.nordic_season_smartlight.protocol import (
    SmartLightError,
)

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

    async def test_reconnect_retries_storage_without_device_writes(self):
        c = self.coordinator
        await c.async_turn_on(brightness=83)
        self.fail_storage()
        await c.async_turn_off()
        await self.disconnect()
        await c.async_refresh()
        self.assertTrue(c.last_update_success)
        self.assertTrue(c._last_saved_state["is_on"])
        self.assertFalse(c.is_on)
        self.restore_storage()
        await c.async_refresh()
        self.assertEqual(await c.storage.async_load(), c._state_snapshot())
        self.assertEqual(self.commands(), [])

    async def test_cancelled_storage_on_reconnect(self):
        c = self.coordinator
        await c.async_turn_on(brightness=79)
        self.fail_storage()
        await c.async_turn_off()
        await self.disconnect()
        c.storage.async_save.side_effect = asyncio.CancelledError()
        with self.assertRaises(asyncio.CancelledError):
            await c._async_update_data()
        self.assertFalse(c._operation_lock.locked())
        self.restore_storage()
        await c.async_refresh()
        self.assertFalse(c.is_on)
        self.assertEqual(c.brightness, 79)
        self.assertEqual(await c.storage.async_load(), c._state_snapshot())
        self.assertEqual(self.commands(), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
