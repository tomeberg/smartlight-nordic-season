"""Config flow for Nordic Season SmartLight."""

import logging

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN, DEFAULT_NAME, DEFAULT_PORT
from .protocol import SmartLightClient, SmartLightError

_LOGGER = logging.getLogger(__name__)


class SmartLightConfigFlow(
    config_entries.ConfigFlow, domain=DOMAIN
):
    """Handle a SmartLight config flow."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Configure a SmartLight device."""
        errors = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            port = user_input[CONF_PORT]

            client = SmartLightClient(host, port)

            try:
                if not host:
                    raise SmartLightError(
                        "Missing network address"
                    )

                identity = await client.identify()

                device_id = (
                    identity["mac"].strip().lower()
                    + "_"
                    + identity["name"].strip().lower()
                )

                if not (
                    identity["mac"].strip()
                    and identity["name"].strip()
                ):
                    raise SmartLightError(
                        "Missing device identity"
                    )

                await self.async_set_unique_id(device_id)

                self._abort_if_unique_id_configured()

                return self.async_create_entry(
                    title=user_input[CONF_NAME],
                    data={
                        CONF_HOST: host,
                        CONF_PORT: port,
                        CONF_NAME: user_input[CONF_NAME],
                        "device_mac": identity["mac"],
                        "device_name": identity["name"],
                    },
                )

            except SmartLightError as error:
                _LOGGER.debug(
                    "SmartLight connection failed: %s",
                    error,
                )
                errors["base"] = "cannot_connect"


        defaults = user_input or {}

        schema = vol.Schema({
            vol.Required(
                CONF_HOST,
                default=defaults.get(CONF_HOST, ""),
            ): cv.string,
            vol.Required(
                CONF_PORT,
                default=defaults.get(
                    CONF_PORT, DEFAULT_PORT
                ),
            ): cv.port,
            vol.Required(
                CONF_NAME,
                default=defaults.get(
                    CONF_NAME, DEFAULT_NAME
                ),
            ): cv.string,
        })

        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )


    async def async_step_reconfigure(self, user_input=None):
        """Update the network address of an existing device."""
        entry = self._get_reconfigure_entry()
        errors = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            port = user_input[CONF_PORT]

            try:
                if not host:
                    raise SmartLightError(
                        "Missing network address"
                    )

                client = SmartLightClient(host, port)
                identity = await client.identify()

                for field in ("mac", "name"):
                    actual = identity[field].strip().lower()
                    expected = entry.data[
                        f"device_{field}"
                    ].strip().lower()

                    if not actual or actual != expected:
                        errors["base"] = "wrong_device"
                        break

                if not errors:
                    return self.async_update_reload_and_abort(
                        entry,
                        data_updates={
                            CONF_HOST: host,
                            CONF_PORT: port,
                        },
                    )

            except SmartLightError as error:
                _LOGGER.debug(
                    "SmartLight reconfigure failed: %s",
                    error,
                )
                errors["base"] = "cannot_connect"

        defaults = user_input or entry.data

        schema = vol.Schema({
            vol.Required(
                CONF_HOST,
                default=defaults[CONF_HOST],
            ): cv.string,
            vol.Required(
                CONF_PORT,
                default=defaults[CONF_PORT],
            ): cv.port,
        })

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=schema,
            errors=errors,
        )
