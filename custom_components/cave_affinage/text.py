from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.text import TextEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_NAME, DEFAULT_NAME, DOMAIN
from .controller import CaveAffinageController


@dataclass(frozen=True)
class CaveTextDesc:
    key: str
    state_key: str
    name: str
    icon: str


TEXTS: tuple[CaveTextDesc, ...] = (
    CaveTextDesc("nom_nouvelle_piece", "new_name", "Nom nouvelle pièce", "mdi:tag-text"),
    CaveTextDesc("epices_aromates", "prep_spices", "Épices aromates", "mdi:mortar-pestle"),
    CaveTextDesc("bois_fumage", "prep_smoke_wood", "Bois fumage", "mdi:pine-tree-fire"),
    CaveTextDesc("notes_preparation", "prep_notes", "Notes préparation", "mdi:note-edit"),
    CaveTextDesc("note_pesee", "log_notes", "Note pesée", "mdi:note-text"),
    CaveTextDesc(
        "commentaire_evaluation",
        "eval_notes",
        "Commentaire évaluation",
        "mdi:comment-check",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    controller: CaveAffinageController = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([CaveTextEntity(entry, controller, desc) for desc in TEXTS])


class CaveTextEntity(TextEntity):
    _attr_has_entity_name = True
    _attr_native_max = 255

    def __init__(
        self,
        entry: ConfigEntry,
        controller: CaveAffinageController,
        desc: CaveTextDesc,
    ) -> None:
        self._controller = controller
        self._desc = desc
        self._attr_name = desc.name
        self._attr_icon = desc.icon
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
    def native_value(self) -> str:
        return str(self._controller.form_state[self._desc.state_key])

    async def async_set_value(self, value: str) -> None:
        self._controller.form_state[self._desc.state_key] = value
        self._controller.notify_listeners()
