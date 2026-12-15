from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_COOLER_SWITCH,
    CONF_DEHUMIDIFIER_SWITCH,
    CONF_FAN_SWITCH,
    CONF_HEATER_SWITCH,
    CONF_HISTORY_RETENTION_DAYS,
    CONF_HUM_HYSTERESIS,
    CONF_HUM_SENSOR,
    CONF_HUMIDIFIER_SWITCH,
    CONF_MIN_CYCLE_SECONDS,
    CONF_NAME,
    CONF_TARGET_HUM,
    CONF_TARGET_TEMP,
    CONF_TEMP_HYSTERESIS,
    CONF_TEMP_SENSOR,
    DEFAULT_HISTORY_RETENTION_DAYS,
    DEFAULT_HUM_HYSTERESIS,
    DEFAULT_MIN_CYCLE_SECONDS,
    DEFAULT_NAME,
    DEFAULT_TARGET_HUM,
    DEFAULT_TARGET_TEMP,
    DEFAULT_TEMP_HYSTERESIS,
    DOMAIN,
)


def _entities_schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_NAME, default=defaults.get(CONF_NAME, DEFAULT_NAME)): str,
            vol.Optional(
                CONF_TEMP_SENSOR,
                description={"suggested_value": defaults.get(CONF_TEMP_SENSOR)},
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="sensor")
            ),
            vol.Optional(
                CONF_HUM_SENSOR,
                description={"suggested_value": defaults.get(CONF_HUM_SENSOR)},
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="sensor")
            ),
            vol.Optional(
                CONF_HEATER_SWITCH,
                description={"suggested_value": defaults.get(CONF_HEATER_SWITCH)},
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["switch", "input_boolean"])
            ),
            vol.Optional(
                CONF_COOLER_SWITCH,
                description={"suggested_value": defaults.get(CONF_COOLER_SWITCH)},
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["switch", "input_boolean"])
            ),
            vol.Optional(
                CONF_HUMIDIFIER_SWITCH,
                description={"suggested_value": defaults.get(CONF_HUMIDIFIER_SWITCH)},
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["switch", "input_boolean"])
            ),
            vol.Optional(
                CONF_DEHUMIDIFIER_SWITCH,
                description={"suggested_value": defaults.get(CONF_DEHUMIDIFIER_SWITCH)},
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["switch", "input_boolean"])
            ),
            vol.Optional(
                CONF_FAN_SWITCH,
                description={"suggested_value": defaults.get(CONF_FAN_SWITCH)},
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["switch", "input_boolean"])
            ),
        }
    )


def _regulation_schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_TARGET_TEMP,
                default=defaults.get(CONF_TARGET_TEMP, DEFAULT_TARGET_TEMP),
            ): vol.Coerce(float),
            vol.Required(
                CONF_TEMP_HYSTERESIS,
                default=defaults.get(CONF_TEMP_HYSTERESIS, DEFAULT_TEMP_HYSTERESIS),
            ): vol.Coerce(float),
            vol.Required(
                CONF_TARGET_HUM,
                default=defaults.get(CONF_TARGET_HUM, DEFAULT_TARGET_HUM),
            ): vol.Coerce(float),
            vol.Required(
                CONF_HUM_HYSTERESIS,
                default=defaults.get(CONF_HUM_HYSTERESIS, DEFAULT_HUM_HYSTERESIS),
            ): vol.Coerce(float),
            vol.Required(
                CONF_MIN_CYCLE_SECONDS,
                default=defaults.get(CONF_MIN_CYCLE_SECONDS, DEFAULT_MIN_CYCLE_SECONDS),
            ): vol.Coerce(int),
            vol.Required(
                CONF_HISTORY_RETENTION_DAYS,
                default=defaults.get(
                    CONF_HISTORY_RETENTION_DAYS, DEFAULT_HISTORY_RETENTION_DAYS
                ),
            ): vol.Coerce(int),
        }
    )


class CaveAffinageConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._user_data: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if user_input is not None:
            self._user_data = user_input
            return await self.async_step_regulation()

        return self.async_show_form(
            step_id="user",
            data_schema=_entities_schema({}),
        )

    async def async_step_regulation(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if user_input is not None:
            full_data = {**self._user_data, **user_input}
            return self.async_create_entry(
                title=full_data.get(CONF_NAME, DEFAULT_NAME),
                data=full_data,
            )

        return self.async_show_form(
            step_id="regulation",
            data_schema=_regulation_schema({}),
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        return CaveAffinageOptionsFlow(config_entry)


class CaveAffinageOptionsFlow(config_entries.OptionsFlow):
    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self.config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current = {**self.config_entry.data, **self.config_entry.options}
        combined_schema = vol.Schema(
            {
                **_entities_schema(current).schema,
                **_regulation_schema(current).schema,
            }
        )
        return self.async_show_form(step_id="init", data_schema=combined_schema)
