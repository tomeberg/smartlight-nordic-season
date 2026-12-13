"""Test SmartLight with the Home Assistant time scheduler."""

import unittest

from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, call, patch
from zoneinfo import ZoneInfo

import test_coordinator

from homeassistant.helpers import event
from homeassistant.util import dt as dt_util

from custom_components.nordic_season_smartlight.protocol import (
    SmartLightError,
)


class TestTimeScheduler(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        await test_coordinator.TestCoordinator.asyncSetUp(self)

        self.zone = ZoneInfo("Europe/Oslo")
        self.now = datetime(
            2026, 12, 13, 11, 3, 10,
            tzinfo=timezone.utc,
        )

        self.scheduled = []

        def schedule(hass, job, point):
            cancel = Mock()

            self.scheduled.append(
                (job, point, cancel)
            )

            return cancel

        patches = [
            patch.object(
                event,
                "async_track_point_in_utc_time",
                side_effect=schedule,
            ),
            patch.object(
                event,
                "time_tracker_utcnow",
                side_effect=lambda: self.now,
            ),
            patch.object(
                event,
                "randint",
                return_value=500000,
            ),
            patch.object(
                dt_util,
                "utcnow",
                side_effect=lambda: self.now,
            ),
            patch.object(
                dt_util,
                "now",
                side_effect=lambda: self.now.astimezone(
                    self.zone
                ),
            ),
            patch.object(
                dt_util,
                "DEFAULT_TIME_ZONE",
                self.zone,
            ),
        ]

        for item in patches:
            item.start()
            self.addCleanup(item.stop)

        self.coordinator.async_start_time_sync()

    async def asyncTearDown(self):
        await test_coordinator.TestCoordinator.asyncTearDown(self)

    async def fire_next(self):
        job, point, cancel = self.scheduled[-1]

        cancel.assert_not_called()

        self.now = point.astimezone(timezone.utc)

        previous_count = len(self.scheduled)

        job.target(self.now)

        self.assertEqual(
            len(self.scheduled),
            previous_count + 1,
        )

        await self.hass.async_block_till_done(
            wait_background_tasks=True
        )

        next_point = self.scheduled[-1][1]

        self.assertEqual(next_point.second, 30)

        self.assertEqual(
            next_point.astimezone(timezone.utc),
            self.now + timedelta(minutes=1),
        )

    async def test_initial_schedule_and_local_time(self):
        self.assertEqual(len(self.scheduled), 1)

        point = self.scheduled[-1][1]

        self.assertEqual(
            point.astimezone(timezone.utc),
            datetime(
                2026, 12, 13, 11, 3, 30, 500000,
                tzinfo=timezone.utc,
            ),
        )

        self.client.sync_time.assert_not_awaited()

        await self.fire_next()

        self.client.sync_time.assert_awaited_once_with(
            12, 3
        )

        self.assertFalse(
            self.coordinator._time_sync_pending
        )

    async def test_periodic_schedule(self):
        for _ in range(28):
            await self.fire_next()

        self.assertEqual(
            self.client.sync_time.await_args_list,
            [
                call(12, 3),
                call(12, 10),
                call(12, 20),
                call(12, 30),
            ],
        )

        self.assertFalse(
            self.coordinator._time_sync_pending
        )

    async def test_failed_ack_retries_next_minute(self):
        self.client.sync_time.side_effect = (
            SmartLightError("Missing ACK")
        )

        await self.fire_next()

        self.assertTrue(
            self.coordinator._time_sync_pending
        )

        self.client.sync_time.side_effect = None

        await self.fire_next()

        self.assertEqual(
            self.client.sync_time.await_args_list,
            [call(12, 3), call(12, 4)],
        )

        self.assertFalse(
            self.coordinator._time_sync_pending
        )

        await self.fire_next()

        self.assertEqual(
            self.client.sync_time.await_count, 2
        )

    async def test_shutdown_cancels_next_schedule(self):
        c = self.coordinator

        await self.fire_next()

        cancel = self.scheduled[-1][2]

        await c.async_shutdown()

        cancel.assert_called_once()

        self.assertIsNone(c._time_sync_unsub)
        self.assertTrue(c._time_sync_stopping)
        self.assertFalse(c._time_sync_tasks)

        await c.async_stop_time_sync()

        cancel.assert_called_once()

    async def test_duplicate_start_keeps_one_schedule(self):
        self.coordinator.async_start_time_sync()
        self.coordinator.async_start_time_sync()

        self.assertEqual(len(self.scheduled), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
