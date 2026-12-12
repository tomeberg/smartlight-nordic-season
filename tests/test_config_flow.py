"""Tests for SmartLight configuration and reconfiguration."""

import unittest

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from custom_components.nordic_season_smartlight.config_flow import (
    SmartLightConfigFlow,
)
from custom_components.nordic_season_smartlight.protocol import (
    SmartLightError,
)

BASE = (
    "custom_components.nordic_season_smartlight"
    ".config_flow"
)


class TestConfigFlow(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.flow = SmartLightConfigFlow()

        self.identity = {
            "mac": "02:00:00:00:01",
            "name": "SmartLightTest",
        }

        self.entry = SimpleNamespace(
            data={
                "host": "192.0.2.1",
                "port": 8899,
                "name": "Juletre",
                "device_mac": self.identity["mac"],
                "device_name": self.identity["name"],
            }
        )

        self.client = AsyncMock()
        self.client.identify.return_value = self.identity

        self.flow.async_set_unique_id = AsyncMock()
        self.flow._abort_if_unique_id_configured = MagicMock()

        self.flow.async_create_entry = MagicMock(
            return_value={"type": "create_entry"}
        )

        self.flow.async_show_form = MagicMock(
            side_effect=lambda **kwargs: kwargs
        )

        self.flow._get_reconfigure_entry = MagicMock(
            return_value=self.entry
        )

        self.flow.async_update_reload_and_abort = MagicMock(
            return_value={"type": "abort"}
        )

        self.patcher = patch(
            BASE + ".SmartLightClient",
            return_value=self.client,
        )

        self.factory = self.patcher.start()
        self.addCleanup(self.patcher.stop)

        self.user_input = {
            "host": "192.0.2.1",
            "port": 8899,
            "name": "Juletre",
        }

        self.new_address = {
            "host": "192.0.2.2",
            "port": 8899,
        }

    async def test_initial_setup(self):
        result = await self.flow.async_step_user(
            self.user_input
        )

        self.assertEqual(result["type"], "create_entry")

        self.flow.async_set_unique_id.assert_awaited_once_with(
            "02:00:00:00:01_smartlighttest"
        )

        self.flow.async_create_entry.assert_called_once_with(
            title="Juletre",
            data=self.entry.data,
        )

    async def test_initial_connection_failure(self):
        self.client.identify.side_effect = SmartLightError(
            "Connection refused"
        )

        result = await self.flow.async_step_user(
            self.user_input
        )

        self.assertEqual(
            result["errors"]["base"],
            "cannot_connect",
        )

        self.flow.async_create_entry.assert_not_called()

    async def test_empty_identity_rejected(self):
        for identity in (
            {"mac": "", "name": "SmartLightTest"},
            {"mac": "02:00:00:00:01", "name": ""},
            {"mac": " ", "name": " "},
        ):
            self.client.identify.return_value = identity

            result = await self.flow.async_step_user(
                self.user_input
            )

            self.assertEqual(
                result["errors"]["base"],
                "cannot_connect",
            )

        self.flow.async_create_entry.assert_not_called()

    async def test_empty_host_rejected(self):
        user_input = dict(self.user_input)
        user_input["host"] = " "

        result = await self.flow.async_step_user(
            user_input
        )

        self.assertEqual(
            result["errors"]["base"],
            "cannot_connect",
        )

        self.client.identify.assert_not_awaited()

    async def test_reconfigure_success(self):
        result = await self.flow.async_step_reconfigure(
            self.new_address
        )

        self.assertEqual(result["type"], "abort")

        self.factory.assert_called_once_with(
            "192.0.2.2", 8899
        )

        self.flow.async_update_reload_and_abort.assert_called_once_with(
            self.entry,
            data_updates=self.new_address,
        )

    async def test_reconfigure_wrong_device(self):
        self.client.identify.return_value = {
            "mac": "02:00:00:00:02",
            "name": "AnotherSmartLight",
        }

        result = await self.flow.async_step_reconfigure(
            self.new_address
        )

        self.assertEqual(
            result["errors"]["base"],
            "wrong_device",
        )

        self.flow.async_update_reload_and_abort.assert_not_called()

    async def test_reconfigure_unreachable(self):
        self.client.identify.side_effect = SmartLightError(
            "Connection timeout"
        )

        result = await self.flow.async_step_reconfigure(
            self.new_address
        )

        self.assertEqual(
            result["errors"]["base"],
            "cannot_connect",
        )

        self.flow.async_update_reload_and_abort.assert_not_called()

    async def test_reconfigure_changed_port(self):
        address = {
            "host": "192.0.2.1",
            "port": 8900,
        }

        await self.flow.async_step_reconfigure(address)

        self.factory.assert_called_once_with(
            "192.0.2.1", 8900
        )

        self.flow.async_update_reload_and_abort.assert_called_once_with(
            self.entry,
            data_updates=address,
        )


if __name__ == "__main__":
    unittest.main()
