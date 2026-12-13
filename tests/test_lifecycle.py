"""Test SmartLight integration lifecycle."""

import unittest

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from homeassistant.exceptions import ConfigEntryNotReady

from custom_components.nordic_season_smartlight import (
    async_setup_entry,
    async_unload_entry,
    PLATFORMS,
)

BASE = "custom_components.nordic_season_smartlight"


class TestLifecycle(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.hass = SimpleNamespace(
            config_entries=SimpleNamespace(
                async_forward_entry_setups=AsyncMock(),
                async_unload_platforms=AsyncMock(
                    return_value=True
                ),
            )
        )

        self.entry = SimpleNamespace(
            runtime_data=None
        )

        self.coordinator = SimpleNamespace(
            async_config_entry_first_refresh=AsyncMock(),
            async_start_time_sync=Mock(),
            async_stop_time_sync=AsyncMock(),
        )

    async def test_successful_setup(self):
        with patch(
            BASE + ".SmartLightCoordinator",
            return_value=self.coordinator,
        ):
            result = await async_setup_entry(
                self.hass, self.entry
            )

        self.assertTrue(result)

        self.coordinator.async_config_entry_first_refresh\
            .assert_awaited_once()

        self.assertIs(
            self.entry.runtime_data,
            self.coordinator,
        )

        self.hass.config_entries.async_forward_entry_setups\
            .assert_awaited_once_with(
                self.entry, PLATFORMS
            )

        self.coordinator.async_start_time_sync.assert_called_once_with()

    async def test_unavailable_at_startup(self):
        self.coordinator.async_config_entry_first_refresh\
            .side_effect = ConfigEntryNotReady(
                "SmartLight unavailable"
            )

        with patch(
            BASE + ".SmartLightCoordinator",
            return_value=self.coordinator,
        ):
            with self.assertRaises(ConfigEntryNotReady):
                await async_setup_entry(
                    self.hass, self.entry
                )

        self.assertIsNone(self.entry.runtime_data)

        self.hass.config_entries.async_forward_entry_setups\
            .assert_not_awaited()

        self.coordinator.async_start_time_sync.assert_not_called()

    async def test_successful_unload(self):
        self.entry.runtime_data = self.coordinator
        result = await async_unload_entry(
            self.hass, self.entry
        )

        self.assertTrue(result)

        self.hass.config_entries.async_unload_platforms\
            .assert_awaited_once_with(
                self.entry, PLATFORMS
            )

        self.coordinator.async_stop_time_sync.assert_awaited_once_with()

    async def test_failed_unload(self):
        self.entry.runtime_data = self.coordinator
        self.hass.config_entries.async_unload_platforms\
            .return_value = False

        result = await async_unload_entry(
            self.hass, self.entry
        )

        self.assertFalse(result)
        self.coordinator.async_stop_time_sync.assert_not_awaited()

    async def test_setup_order(self):
        events = []

        self.coordinator.async_start_time_sync.side_effect = (
            lambda: events.append("time_sync")
        )

        async def refresh():
            events.append("refresh")

        async def forward(entry, platforms):
            self.assertIs(
                entry.runtime_data,
                self.coordinator,
            )
            events.append("platforms")

        self.coordinator.async_config_entry_first_refresh\
            .side_effect = refresh

        self.hass.config_entries.async_forward_entry_setups\
            .side_effect = forward

        with patch(
            BASE + ".SmartLightCoordinator",
            return_value=self.coordinator,
        ):
            await async_setup_entry(
                self.hass, self.entry
            )

        self.assertEqual(
            events,
            ["refresh", "platforms", "time_sync"],
        )


    async def test_failed_platform_setup(self):
        self.hass.config_entries.async_forward_entry_setups.side_effect = (
            RuntimeError("Platform setup failed")
        )

        with patch(
            BASE + ".SmartLightCoordinator",
            return_value=self.coordinator,
        ):
            with self.assertRaises(RuntimeError):
                await async_setup_entry(
                    self.hass, self.entry
                )

        self.coordinator.async_start_time_sync.assert_not_called()


if __name__ == "__main__":
    unittest.main()
