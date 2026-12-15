from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CHARCUTERIE_TYPES,
    CLOSE_ACTIONS,
    CONF_NAME,
    DEFAULT_NAME,
    DOMAIN,
    PREP_METHODS,
)
from .controller import CaveAffinageController


@dataclass(frozen=True)
class CaveSelectDesc:
    key: str
    state_key: str
    name: str
    icon: str
    options: list[str]


SELECTS: tuple[CaveSelectDesc, ...] = (
    CaveSelectDesc(
        "type_nouvelle_piece",
        "new_type",
        "Type nouvelle pièce",
        "mdi:food-steak",
        CHARCUTERIE_TYPES,
    ),
    CaveSelectDesc(
        "methode_preparation",
        "prep_method",
        "Méthode préparation",
        "mdi:chef-hat",
        PREP_METHODS,
    ),
    CaveSelectDesc(
        "action_cloture",
        "close_action",
        "Action clôture",
        "mdi:clipboard-check",
        CLOSE_ACTIONS,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    controller: CaveAffinageController = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([CaveSelectEntity(entry, controller, desc) for desc in SELECTS])


class CaveSelectEntity(SelectEntity):
    _attr_has_entity_name = True

    def __init__(
        self,
        entry: ConfigEntry,
        controller: CaveAffinageController,
        desc: CaveSelectDesc,
    ) -> None:
        self._controller = controller
        self._desc = desc
        self._attr_name = desc.name
        self._attr_icon = desc.icon
        self._attr_options = desc.options
        self._attr_unique_id = f"{entry.entry_id}_{desc.key}"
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
    def current_option(self) -> str:
        return str(self._controller.form_state[self._desc.state_key])

    async def async_select_option(self, option: str) -> None:
        self._controller.form_state[self._desc.state_key] = option
        self._controller.notify_listeners()
