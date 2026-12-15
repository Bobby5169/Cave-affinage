from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfMass, UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_NAME, DEFAULT_NAME, DOMAIN
from .controller import CaveAffinageController


@dataclass(frozen=True)
class CaveNumberDesc:
    key: str
    name: str
    icon: str
    min_value: float
    max_value: float
    step: float
    unit: str | None


NUMBERS: tuple[CaveNumberDesc, ...] = (
    CaveNumberDesc(
        "hysteresis_temperature",
        "Hystérésis température",
        "mdi:thermometer-lines",
        0.1,
        5.0,
        0.1,
        UnitOfTemperature.CELSIUS,
    ),
    CaveNumberDesc(
        "hysteresis_hygrometrie",
        "Hystérésis hygrométrie",
        "mdi:water-percent",
        1.0,
        15.0,
        0.5,
        PERCENTAGE,
    ),
    CaveNumberDesc(
        "poids_initial",
        "Poids initial",
        "mdi:scale",
        10.0,
        50000.0,
        1.0,
        UnitOfMass.GRAMS,
    ),
    CaveNumberDesc(
        "poids_objectif",
        "Poids objectif",
        "mdi:target",
        10.0,
        50000.0,
        1.0,
        UnitOfMass.GRAMS,
    ),
    CaveNumberDesc(
        "quantite_sel",
        "Quantité sel",
        "mdi:shaker-outline",
        0.0,
        5000.0,
        0.5,
        UnitOfMass.GRAMS,
    ),
    CaveNumberDesc(
        "duree_fumage",
        "Durée fumage",
        "mdi:smoke",
        0.0,
        240.0,
        0.5,
        UnitOfTime.HOURS,
    ),
    CaveNumberDesc(
        "id_piece",
        "ID pièce",
        "mdi:identifier",
        1.0,
        100000.0,
        1.0,
        None,
    ),
    CaveNumberDesc(
        "poids_releve",
        "Poids relevé",
        "mdi:scale-balance",
        1.0,
        50000.0,
        1.0,
        UnitOfMass.GRAMS,
    ),
    CaveNumberDesc(
        "note_evaluation",
        "Note évaluation",
        "mdi:star",
        1.0,
        10.0,
        0.5,
        None,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    controller: CaveAffinageController = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([CaveNumberEntity(entry, controller, desc) for desc in NUMBERS])


class CaveNumberEntity(NumberEntity):
    _attr_has_entity_name = True
    _attr_mode = NumberMode.BOX

    def __init__(
        self,
        entry: ConfigEntry,
        controller: CaveAffinageController,
        desc: CaveNumberDesc,
    ) -> None:
        self._controller = controller
        self._desc = desc
        self._attr_name = desc.name
        self._attr_icon = desc.icon
        self._attr_unique_id = f"{entry.entry_id}_{desc.key}"
        self._attr_native_min_value = desc.min_value
        self._attr_native_max_value = desc.max_value
        self._attr_native_step = desc.step
        self._attr_native_unit_of_measurement = desc.unit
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
    def native_value(self) -> float:
        k = self._desc.key
        if k == "hysteresis_temperature":
            return self._controller.temp_hysteresis
        if k == "hysteresis_hygrometrie":
            return self._controller.hum_hysteresis
        mapping = {
            "poids_initial": "new_initial_weight",
            "poids_objectif": "new_target_weight",
            "quantite_sel": "prep_salt_g",
            "duree_fumage": "prep_smoke_hours",
            "id_piece": "item_id",
            "poids_releve": "log_weight",
            "note_evaluation": "eval_rating",
        }
        return float(self._controller.form_state[mapping[k]])

    async def async_set_native_value(self, value: float) -> None:
        k = self._desc.key
        if k == "hysteresis_temperature":
            await self._controller.async_set_hysteresis(temp_hysteresis=value)
            return
        if k == "hysteresis_hygrometrie":
            await self._controller.async_set_hysteresis(hum_hysteresis=value)
            return
        mapping = {
            "poids_initial": "new_initial_weight",
            "poids_objectif": "new_target_weight",
            "quantite_sel": "prep_salt_g",
            "duree_fumage": "prep_smoke_hours",
            "id_piece": "item_id",
            "poids_releve": "log_weight",
            "note_evaluation": "eval_rating",
        }
        self._controller.form_state[mapping[k]] = int(value) if k == "id_piece" else float(value)
        self._controller.notify_listeners()
