from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_NAME, DEFAULT_NAME, DOMAIN
from .controller import CaveAffinageController


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    controller: CaveAffinageController = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([CaveSmokedSwitchEntity(entry, controller)])


class CaveSmokedSwitchEntity(SwitchEntity):
    _attr_has_entity_name = True
    _attr_name = "Pièce fumée"
    _attr_icon = "mdi:fire"

    def __init__(self, entry: ConfigEntry, controller: CaveAffinageController) -> None:
        self._controller = controller
        self._attr_unique_id = f"{entry.entry_id}_piece_fumee"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.data.get(CONF_NAME, DEFAULT_NAME),
            manufacturer="Bobby5169",
            model="Cave d'Affinage",
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._controller.register_listener(self._handle_update))

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()

    @property
    def is_on(self) -> bool:
        return bool(self._controller.form_state["prep_smoked"])

    async def async_turn_on(self, **kwargs: Any) -> None:
        self._controller.form_state["prep_smoked"] = True
        self._controller.notify_listeners()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._controller.form_state["prep_smoked"] = False
        self._controller.notify_listeners()
