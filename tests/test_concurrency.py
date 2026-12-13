"""Test concurrent SmartLight operations."""

import asyncio
import unittest

from datetime import datetime
from unittest.mock import call, Mock, patch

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


class TestConcurrency(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        await test_coordinator.TestCoordinator.asyncSetUp(self)

        self.tasks = []

        self.clock = Mock(
            return_value=datetime(2026, 12, 13, 12, 10, 30)
        )

        clock_patch = patch(
            BASE + ".dt_util.now",
            self.clock,
        )

        clock_patch.start()
        self.addCleanup(clock_patch.stop)

        tracker_patch = patch(
            BASE + ".async_track_time_change",
            return_value=Mock(),
        )

        tracker_patch.start()
        self.addCleanup(tracker_patch.stop)

        self.coordinator.async_start_time_sync()

    async def asyncTearDown(self):
        for task in self.tasks:
            if not task.done():
                task.cancel()

        if self.tasks:
            await asyncio.gather(
                *self.tasks, return_exceptions=True
            )

        await test_coordinator.TestCoordinator.asyncTearDown(self)

    def start(self, coroutine):
        task = asyncio.create_task(coroutine)
        self.tasks.append(task)
        return task

    async def finish(self, *tasks):
        await asyncio.wait_for(
            asyncio.gather(*tasks), timeout=3
        )

    def tick(self):
        return self.coordinator._async_time_sync_tick(
            self.clock.return_value
        )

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

    async def test_overlapping_clock_sync(self):
        c = self.coordinator
        started = asyncio.Event()
        release = asyncio.Event()

        async def sync(hour, minute):
            started.set()
            await release.wait()

        self.client.sync_time.side_effect = sync

        first = self.start(self.tick())

        await asyncio.wait_for(
            started.wait(), timeout=2
        )

        second = self.start(self.tick())
        await asyncio.sleep(0)

        self.assertFalse(second.done())
        self.assertTrue(c._operation_lock.locked())
        self.assertEqual(self.client.sync_time.await_count, 1)

        release.set()

        await self.finish(first, second)

        self.client.sync_time.assert_awaited_once_with(12, 10)
        self.client.identify.assert_awaited_once()

        self.assertFalse(c._time_sync_pending)
        self.assertFalse(c._operation_lock.locked())
        self.assertFalse(c._time_sync_tasks)

    async def test_lock_released_inside_window(self):
        c = self.coordinator

        async with c._operation_lock:
            task = self.start(self.tick())
            await asyncio.sleep(0)

            self.assertFalse(task.done())
            self.client.sync_time.assert_not_awaited()

            self.clock.return_value = datetime(
                2026, 12, 13, 12, 10, 34
            )

        await self.finish(task)

        self.client.sync_time.assert_awaited_once_with(12, 10)
        self.assertFalse(c._time_sync_pending)

    async def test_lock_released_outside_window(self):
        c = self.coordinator

        async with c._operation_lock:
            task = self.start(self.tick())
            await asyncio.sleep(0)

            self.clock.return_value = datetime(
                2026, 12, 13, 12, 10, 36
            )

        await self.finish(task)

        self.client.sync_time.assert_not_awaited()
        self.assertTrue(c._time_sync_pending)

        self.clock.return_value = datetime(
            2026, 12, 13, 12, 11, 30
        )

        await self.tick()

        self.client.sync_time.assert_awaited_once_with(12, 11)
        self.assertFalse(c._time_sync_pending)

    async def test_stale_clock_task(self):
        c = self.coordinator

        async with c._operation_lock:
            task = self.start(self.tick())
            await asyncio.sleep(0)

            self.clock.return_value = datetime(
                2026, 12, 13, 12, 11, 30
            )

        await self.finish(task)

        self.client.sync_time.assert_not_awaited()
        self.assertTrue(c._time_sync_pending)

        await self.tick()

        self.client.sync_time.assert_awaited_once_with(12, 11)

    async def test_periodic_sync_delayed_into_next_minute(self):
        c = self.coordinator
        c._time_sync_pending = False

        async with c._operation_lock:
            task = self.start(self.tick())
            await asyncio.sleep(0)

            self.clock.return_value = datetime(
                2026, 12, 13, 12, 11, 0
            )

        await self.finish(task)

        self.client.sync_time.assert_not_awaited()
        self.assertTrue(c._time_sync_pending)

        self.clock.return_value = datetime(
            2026, 12, 13, 12, 11, 30
        )

        await self.tick()

        self.client.sync_time.assert_awaited_once_with(12, 11)
        self.assertFalse(c._time_sync_pending)

    async def test_periodic_callback_arrives_late(self):
        c = self.coordinator
        c._time_sync_pending = False

        scheduled = datetime(
            2026, 12, 13, 12, 10, 30
        )

        self.clock.return_value = datetime(
            2026, 12, 13, 12, 11, 0
        )

        await c._async_time_sync_tick(scheduled)

        self.client.sync_time.assert_not_awaited()
        self.assertTrue(c._time_sync_pending)

    async def test_stale_duplicate_does_not_rearm_sync(self):
        c = self.coordinator

        await self.tick()

        scheduled = self.clock.return_value

        self.clock.return_value = datetime(
            2026, 12, 13, 12, 20, 30
        )

        await c._async_time_sync_tick(scheduled)

        self.client.sync_time.assert_awaited_once_with(12, 10)
        self.assertFalse(c._time_sync_pending)

    async def test_overlapping_sync_failed_ack(self):
        c = self.coordinator
        started = asyncio.Event()
        release = asyncio.Event()

        async def sync(hour, minute):
            started.set()
            await release.wait()
            raise SmartLightError("Missing ACK")

        self.client.sync_time.side_effect = sync

        first = self.start(self.tick())

        await asyncio.wait_for(
            started.wait(), timeout=2
        )

        second = self.start(self.tick())
        await asyncio.sleep(0)

        release.set()

        await self.finish(first, second)

        self.client.sync_time.assert_awaited_once_with(12, 10)
        self.assertTrue(c._time_sync_pending)

        self.client.sync_time.side_effect = None

        self.clock.return_value = datetime(
            2026, 12, 13, 12, 11, 30
        )

        await self.tick()

        self.assertEqual(
            self.client.sync_time.await_count, 2
        )
        self.client.sync_time.assert_awaited_with(12, 11)
        self.assertFalse(c._time_sync_pending)

    async def test_daylight_saving_fall_back(self):
        from zoneinfo import ZoneInfo

        zone = ZoneInfo("Europe/Oslo")
        c = self.coordinator

        for fold in (0, 1):
            self.clock.return_value = datetime(
                2026, 10, 25, 2, 30, 30,
                tzinfo=zone,
                fold=fold,
            )

            await self.tick()
            await self.tick()

        self.assertEqual(
            self.client.sync_time.await_args_list,
            [call(2, 30), call(2, 30)],
        )

        self.assertFalse(c._time_sync_pending)

    async def test_daylight_saving_spring_forward(self):
        from zoneinfo import ZoneInfo

        zone = ZoneInfo("Europe/Oslo")
        c = self.coordinator

        self.clock.return_value = datetime(
            2026, 3, 29, 1, 50, 30,
            tzinfo=zone,
        )

        await self.tick()

        self.clock.return_value = datetime(
            2026, 3, 29, 3, 0, 30,
            tzinfo=zone,
        )

        await self.tick()

        self.assertEqual(
            self.client.sync_time.await_args_list,
            [call(1, 50), call(3, 0)],
        )

        self.assertFalse(c._time_sync_pending)

    async def test_cancelled_clock_sync_retries(self):
        c = self.coordinator
        started = asyncio.Event()

        c._time_sync_pending = False

        async def sync(hour, minute):
            started.set()
            await asyncio.Event().wait()

        self.client.sync_time.side_effect = sync

        task = self.start(self.tick())

        await asyncio.wait_for(
            started.wait(), timeout=2
        )

        task.cancel()

        with self.assertRaises(asyncio.CancelledError):
            await task

        self.assertFalse(c._operation_lock.locked())
        self.assertFalse(c._time_sync_tasks)
        self.assertTrue(c._time_sync_pending)

        self.client.sync_time.side_effect = None

        self.clock.return_value = datetime(
            2026, 12, 13, 12, 11, 30
        )

        await self.tick()

        self.assertEqual(self.client.sync_time.await_count, 2)
        self.client.sync_time.assert_awaited_with(12, 11)
        self.assertFalse(c._time_sync_pending)

    async def test_manual_off_during_recovery(self):
        c = self.coordinator

        await self.disconnect()

        started = asyncio.Event()
        release = asyncio.Event()

        async def effect(value):
            started.set()
            await release.wait()

        self.client.set_effect.side_effect = effect

        recovery = self.start(c.async_refresh())

        await asyncio.wait_for(
            started.wait(), timeout=2
        )

        manual = self.start(c.async_turn_off())
        await asyncio.sleep(0)

        self.client.turn_off.assert_not_awaited()
        self.assertFalse(manual.done())

        release.set()

        await self.finish(recovery, manual)

        self.assertEqual(
            self.commands(),
            RECOVERY_COMMANDS + [call.turn_off()],
        )

        self.assertFalse(c.is_on)
        self.assertFalse(c._recovery_pending)
        self.assertTrue(c.last_update_success)
        self.assertFalse(c._operation_lock.locked())

        stored = await c.storage.async_load()
        self.assertFalse(stored["is_on"])

    async def test_concurrent_polling_single_recovery(self):
        c = self.coordinator

        await self.disconnect()

        started = asyncio.Event()
        release = asyncio.Event()

        async def effect(value):
            started.set()
            await release.wait()

        self.client.set_effect.side_effect = effect

        first = self.start(c.async_refresh())

        await asyncio.wait_for(
            started.wait(), timeout=2
        )

        second = self.start(c.async_refresh())
        await asyncio.sleep(0)

        release.set()

        await self.finish(first, second)

        self.assertEqual(
            self.commands(), RECOVERY_COMMANDS
        )

        self.assertFalse(c._recovery_pending)
        self.assertTrue(c.last_update_success)
        self.assertFalse(c._operation_lock.locked())

    async def test_timer_button_no_duplicate_recovery_commands(self):
        c = self.coordinator

        await self.disconnect()
        await c.async_disable_timers()

        self.assertEqual(
            self.commands(), RECOVERY_COMMANDS
        )

        self.assertEqual(
            self.client.disable_timer.await_args_list,
            [call(1), call(2)],
        )

        self.assertTrue(c.last_update_success)
        self.assertFalse(c._recovery_pending)
        self.assertTrue(c.is_on)
        self.assertEqual(c.brightness, 255)


if __name__ == "__main__":
    unittest.main(verbosity=2)
