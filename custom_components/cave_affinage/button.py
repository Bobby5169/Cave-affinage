from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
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
    async_add_entities(
        [
            CaveAddPieceButton(entry, controller),
            CaveLogWeightButton(entry, controller),
            CaveCloseOrDeleteButton(entry, controller),
        ]
    )


class _BaseCaveButton(ButtonEntity):
    _attr_has_entity_name = True

    def __init__(self, entry: ConfigEntry, controller: CaveAffinageController) -> None:
        self._controller = controller
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.data.get(CONF_NAME, DEFAULT_NAME),
            manufacturer="Bobby5169",
            model="Cave d'Affinage",
        )


class CaveAddPieceButton(_BaseCaveButton):
    _attr_name = "Ajouter la pièce"
    _attr_icon = "mdi:plus-box"

    def __init__(self, entry: ConfigEntry, controller: CaveAffinageController) -> None:
        super().__init__(entry, controller)
        self._attr_unique_id = f"{entry.entry_id}_ajouter_la_piece"

    async def async_press(self) -> None:
        fs = self._controller.form_state
        name = str(fs["new_name"]).strip()
        if not name:
            return
        await self._controller.async_add_item(
            name=name,
            charcuterie_type=str(fs["new_type"]),
            initial_weight_g=float(fs["new_initial_weight"]),
            target_weight_g=float(fs["new_target_weight"]),
            preparation={
                "method": fs["prep_method"],
                "salt_g": fs["prep_salt_g"],
                "spices": fs["prep_spices"],
                "smoked": fs["prep_smoked"],
                "smoke_hours": fs["prep_smoke_hours"],
                "smoke_wood": fs["prep_smoke_wood"],
                "notes": fs["prep_notes"],
            },
        )
        fs["new_name"] = ""
        fs["prep_notes"] = ""
        self._controller.notify_listeners()


class CaveLogWeightButton(_BaseCaveButton):
    _attr_name = "Enregistrer la pesée"
    _attr_icon = "mdi:scale-balance"

    def __init__(self, entry: ConfigEntry, controller: CaveAffinageController) -> None:
        super().__init__(entry, controller)
        self._attr_unique_id = f"{entry.entry_id}_enregistrer_la_pesee"

    async def async_press(self) -> None:
        fs = self._controller.form_state
        await self._controller.async_log_weight(
            item_id=int(fs["item_id"]),
            weight_g=float(fs["log_weight"]),
            notes=str(fs["log_notes"]),
        )
        fs["log_notes"] = ""
        self._controller.notify_listeners()


class CaveCloseOrDeleteButton(_BaseCaveButton):
    _attr_name = "Valider évaluation ou suppression"
    _attr_icon = "mdi:clipboard-check-outline"

    def __init__(self, entry: ConfigEntry, controller: CaveAffinageController) -> None:
        super().__init__(entry, controller)
        self._attr_unique_id = f"{entry.entry_id}_valider_evaluation_ou_suppression"

    async def async_press(self) -> None:
        fs = self._controller.form_state
        item_id = int(fs["item_id"])
        action = str(fs["close_action"])
        if action == "deleted":
            await self._controller.async_delete_item(item_id)
        else:
            await self._controller.async_complete_item(
                item_id=item_id,
                status=action,
                rating=float(fs["eval_rating"]),
                evaluation_notes=str(fs["eval_notes"]),
            )
            fs["eval_notes"] = ""
        self._controller.notify_listeners()
