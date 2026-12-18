"""Test automatic SmartLight clock synchronization."""

import asyncio
import unittest

from datetime import datetime
from unittest.mock import Mock, patch

import test_coordinator

from custom_components.nordic_season_smartlight.protocol import (
    SmartLightError,
)

BASE = (
    "custom_components.nordic_season_smartlight.coordinator"
)


class TestTimeSync(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        await test_coordinator.TestCoordinator.asyncSetUp(self)

        self.unsubscribe = Mock()

        self.tracker = Mock(
            return_value=self.unsubscribe
        )

        self.tracker_patch = patch(
            BASE + ".async_track_time_change",
            self.tracker,
        )

        self.tracker_patch.start()
        self.addCleanup(self.tracker_patch.stop)

        self.clock = Mock(
            return_value=datetime(2026, 12, 13, 12, 3, 30)
        )

        self.clock_patch = patch(
            BASE + ".dt_util.now",
            self.clock,
        )

        self.clock_patch.start()
        self.addCleanup(self.clock_patch.stop)

        self.coordinator.async_start_time_sync()

    async def asyncTearDown(self):
        await test_coordinator.TestCoordinator.asyncTearDown(self)

    async def tick(self, hour=12, minute=3, second=30):
        now = datetime(
            2026, 12, 13, hour, minute, second
        )

        self.clock.return_value = now

        await self.coordinator._async_time_sync_tick(now)

    async def test_listener_registration(self):
        c = self.coordinator

        self.tracker.assert_called_once_with(
            self.hass,
            c._async_time_sync_tick,
            second=30,
        )

    async def test_duplicate_start(self):
        self.coordinator.async_start_time_sync()
        self.coordinator.async_start_time_sync()

        self.tracker.assert_called_once()

    async def test_initial_sync(self):
        await self.tick(12, 3)

        self.client.sync_time.assert_awaited_once_with(
            12, 3
        )

        self.assertFalse(
            self.coordinator._time_sync_pending
        )

    async def test_periodic_sync(self):
        c = self.coordinator
        c._time_sync_pending = False

        for minute in range(0, 60, 10):
            await self.tick(12, minute)

        self.assertEqual(
            self.client.sync_time.await_count, 6
        )

        self.assertFalse(c._time_sync_pending)

    async def test_skip_non_periodic_minutes(self):
        self.coordinator._time_sync_pending = False

        for minute in range(60):
            if minute % 10 != 0:
                await self.tick(12, minute)

        self.client.sync_time.assert_not_awaited()

    async def test_sync_when_light_off(self):
        self.coordinator.is_on = False

        await self.tick()

        self.client.sync_time.assert_awaited_once()
        self.assertFalse(self.coordinator.is_on)

    async def test_unavailable_device(self):
        c = self.coordinator
        c.last_update_success = False
        c._time_sync_pending = False

        await self.tick()

        self.client.identify.assert_not_awaited()
        self.client.sync_time.assert_not_awaited()
        self.assertTrue(c._time_sync_pending)

    async def test_reconnect_rearms_clock_only(self):
        c = self.coordinator
        c._time_sync_pending = False
        self.client.identify.side_effect = SmartLightError("Offline")
        await c.async_refresh()
        self.client.identify.side_effect = None
        self.client.reset_mock()
        await c.async_refresh()
        self.assertTrue(c._time_sync_pending)
        await self.tick(12, 3)
        self.client.sync_time.assert_awaited_once_with(12, 3)
        self.client.disable_timer.assert_not_awaited()
        self.client.set_effect.assert_not_awaited()
        self.client.set_brightness.assert_not_awaited()
        self.assertFalse(c._time_sync_pending)

    async def test_retry_after_failed_ack(self):
        c = self.coordinator

        self.client.sync_time.side_effect = (
            SmartLightError("Missing ACK")
        )

        await self.tick(12, 3)

        self.assertTrue(c._time_sync_pending)
        self.assertTrue(c.last_update_success)

        self.client.sync_time.side_effect = None

        await self.tick(12, 4)

        self.assertEqual(
            self.client.sync_time.await_count, 2
        )

        self.client.sync_time.assert_awaited_with(
            12, 4
        )

        self.assertFalse(c._time_sync_pending)

    async def test_outside_allowed_window(self):
        for second in (0, 24, 36, 59):
            with self.subTest(second=second):
                await self.tick(second=second)

        self.client.sync_time.assert_not_awaited()

        self.assertTrue(
            self.coordinator._time_sync_pending
        )

    async def test_allowed_window_boundaries(self):
        c = self.coordinator

        for minute, second in ((3, 25), (4, 35)):
            c._time_sync_pending = True
            await self.tick(minute=minute, second=second)

        self.assertEqual(
            self.client.sync_time.await_count, 2
        )

    async def test_duplicate_sync_same_minute(self):
        c = self.coordinator

        await self.tick(12, 10, 25)
        await self.tick(12, 10, 35)

        self.client.sync_time.assert_awaited_once_with(12, 10)
        self.client.identify.assert_awaited_once()
        self.assertFalse(c._time_sync_pending)

        await self.tick(12, 20, 30)

        self.assertEqual(self.client.sync_time.await_count, 2)
        self.client.sync_time.assert_awaited_with(12, 20)

    async def test_identity_check_delays_sync(self):
        async def identify():
            self.clock.return_value = datetime(
                2026, 12, 13, 12, 3, 36
            )

            return self.identity

        self.client.identify.side_effect = identify

        await self.tick()

        self.client.identify.assert_awaited_once()
        self.client.sync_time.assert_not_awaited()

        self.assertTrue(
            self.coordinator._time_sync_pending
        )

    async def test_wrong_identity(self):
        self.client.identify.return_value = {
            "mac": "wrong",
            "name": "wrong",
        }

        await self.tick()

        self.client.sync_time.assert_not_awaited()

        self.assertTrue(
            self.coordinator._time_sync_pending
        )

    async def test_light_state_unchanged(self):
        c = self.coordinator

        c.is_on = True
        c.brightness = 128
        c.effect = "Combination"
        c.speed = 64

        before = c._state_snapshot()

        await self.tick()

        self.assertEqual(
            c._state_snapshot(), before
        )

        self.client.set_effect.assert_not_awaited()
        self.client.set_brightness.assert_not_awaited()
        self.client.set_speed.assert_not_awaited()
        self.client.turn_off.assert_not_awaited()
        self.client.disable_timer.assert_not_awaited()

    async def test_stop_removes_listener(self):
        c = self.coordinator

        await c.async_stop_time_sync()
        await c.async_stop_time_sync()

        self.unsubscribe.assert_called_once()
        self.assertIsNone(c._time_sync_unsub)
        self.assertTrue(c._time_sync_stopping)

        await self.tick()

        self.client.sync_time.assert_not_awaited()

    async def test_stop_during_active_sync(self):
        c = self.coordinator
        started = asyncio.Event()

        async def delayed_sync(*args):
            started.set()
            await asyncio.sleep(60)

        self.client.sync_time.side_effect = delayed_sync

        task = asyncio.create_task(self.tick())

        try:
            await asyncio.wait_for(
                started.wait(), timeout=2
            )

            await asyncio.wait_for(
                c.async_stop_time_sync(), timeout=2
            )

            self.assertTrue(task.cancelled())
            self.assertFalse(c._operation_lock.locked())
            self.assertFalse(c._time_sync_tasks)

        finally:
            if not task.done():
                task.cancel()

            await asyncio.gather(
                task, return_exceptions=True
            )

    async def test_waits_for_operation_lock(self):
        c = self.coordinator

        await c._operation_lock.acquire()

        task = asyncio.create_task(self.tick())

        try:
            await asyncio.sleep(0)

            self.assertFalse(task.done())
            self.client.identify.assert_not_awaited()
            self.client.sync_time.assert_not_awaited()

        finally:
            c._operation_lock.release()

        await asyncio.wait_for(task, timeout=2)

        self.client.sync_time.assert_awaited_once()

    async def test_shutdown_stops_clock_sync(self):
        c = self.coordinator

        await c.async_shutdown()

        self.unsubscribe.assert_called_once()
        self.assertTrue(c._time_sync_stopping)

        await self.tick()

        self.client.sync_time.assert_not_awaited()


if __name__ == "__main__":
    unittest.main(verbosity=2)
