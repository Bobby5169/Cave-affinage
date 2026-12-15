from __future__ import annotations

from datetime import datetime, timedelta, timezone
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval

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
    CONF_TARGET_HUM,
    CONF_TARGET_TEMP,
    CONF_TEMP_HYSTERESIS,
    CONF_TEMP_SENSOR,
    DEFAULT_HISTORY_RETENTION_DAYS,
    DEFAULT_HUM_HYSTERESIS,
    DEFAULT_MIN_CYCLE_SECONDS,
    DEFAULT_TARGET_HUM,
    DEFAULT_TARGET_TEMP,
    DEFAULT_TEMP_HYSTERESIS,
    DOMAIN,
)
from .database import CaveDatabase

_LOGGER = logging.getLogger(__name__)


class CaveController:
    """Contrôleur principal de régulation climatique et de suivi."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, db: CaveDatabase) -> None:
        self.hass = hass
        self.entry = entry
        self.db = db
        self.signal_update = f"{DOMAIN}_update_{entry.entry_id}"

        self.enabled: bool = True
        self.target_temp: float = float(self._get_cfg(CONF_TARGET_TEMP, DEFAULT_TARGET_TEMP))
        self.target_hum: float = float(self._get_cfg(CONF_TARGET_HUM, DEFAULT_TARGET_HUM))

        self.current_temp: float | None = None
        self.current_hum: float | None = None
        self.active_cycle: str = "idle" # idle, heating, cooling, humidifying, dehumidifying
        self.items_cache: list[dict[str, Any]] = []
        self.stats_24h: dict[str, float | None] = {}

        self._last_switch_change: dict[str, datetime] = {}
        self._unsub_listeners: list[Any] = []

    def _get_cfg(self, key: str, default: Any = None) -> Any:
        return self.entry.options.get(key, self.entry.data.get(key, default))

    async def async_start(self) -> None:
        """Démarre l'écoute des capteurs et les tâches périodiques."""
        await self.async_refresh_db_cache()
        self._read_sensors()

        tracked = [self._get_cfg(CONF_TEMP_SENSOR), self._get_cfg(CONF_HUM_SENSOR)]
        tracked = [ent for ent in tracked if ent]

        if tracked:
            self._unsub_listeners.append(
                async_track_state_change_event(self.hass, tracked, self._on_sensor_change)
            )

        # Enregistrement historique T°/HR toutes les 5 minutes
        self._unsub_listeners.append(
            async_track_time_interval(self.hass, self._async_log_env, timedelta(minutes=5))
        )
        # Purge quotidienne de l'historique ancien
        self._unsub_listeners.append(
            async_track_time_interval(self.hass, self._async_purge_history, timedelta(hours=24))
        )

        await self.async_evaluate()

    async def async_stop(self) -> None:
        for unsub in self._unsub_listeners:
            unsub()
        self._unsub_listeners.clear()

    @callback
    def _on_sensor_change(self, event: Event) -> None:
        self._read_sensors()
        self.hass.async_create_task(self.async_evaluate())

    def _read_sensors(self) -> None:
        temp_id = self._get_cfg(CONF_TEMP_SENSOR)
        hum_id = self._get_cfg(CONF_HUM_SENSOR)

        if temp_id and (st := self.hass.states.get(temp_id)):
            if st.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                try:
                    self.current_temp = float(st.state)
                except ValueError:
                    pass

        if hum_id and (st := self.hass.states.get(hum_id)):
            if st.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                try:
                    self.current_hum = float(st.state)
                except ValueError:
                    pass

    async def _set_switch(self, entity_id: str | None, turn_on: bool) -> bool:
        """Active ou désactive un actionneur en respectant le délai anti-court-cycle."""
        if not entity_id:
            return False

        state = self.hass.states.get(entity_id)
        if state is None:
            return False

        is_currently_on = state.state == STATE_ON
        if is_currently_on == turn_on:
            return is_currently_on

        min_cycle = int(self._get_cfg(CONF_MIN_CYCLE_SECONDS, DEFAULT_MIN_CYCLE_SECONDS))
        last_change = self._last_switch_change.get(entity_id)
        now = datetime.now(timezone.utc)

        if last_change and (now - last_change).total_seconds() < min_cycle:
            _LOGGER.debug("Anti-court-cycle actif pour %s", entity_id)
            return is_currently_on

        service = "turn_on" if turn_on else "turn_off"
        await self.hass.services.async_call(
            "homeassistant", service, {"entity_id": entity_id}, blocking=False
        )
        self._last_switch_change[entity_id] = now
        return turn_on

    async def async_evaluate(self) -> None:
        """Évalue les cycles chaud/froid et humidification/déshumidification."""
        heater = self._get_cfg(CONF_HEATER_SWITCH)
        cooler = self._get_cfg(CONF_COOLER_SWITCH)
        humidifier = self._get_cfg(CONF_HUMIDIFIER_SWITCH)
        dehumidifier = self._get_cfg(CONF_DEHUMIDIFIER_SWITCH)
        fan = self._get_cfg(CONF_FAN_SWITCH)

        if not self.enabled:
            for sw in (heater, cooler, humidifier, dehumidifier, fan):
                await self._set_switch(sw, False)
            self.active_cycle = "off"
            async_dispatcher_send(self.hass, self.signal_update)
            return

        temp_hyst = float(self._get_cfg(CONF_TEMP_HYSTERESIS, DEFAULT_TEMP_HYSTERESIS))
        hum_hyst = float(self._get_cfg(CONF_HUM_HYSTERESIS, DEFAULT_HUM_HYSTERESIS))

        heating = False
        cooling = False
        humidifying = False
        dehumidifying = False

        # --- Régulation Température ---
        if self.current_temp is not None:
            if self.current_temp < (self.target_temp - temp_hyst):
                cooling = await self._set_switch(cooler, False)
                heating = await self._set_switch(heater, True)
            elif self.current_temp > (self.target_temp + temp_hyst):
                heating = await self._set_switch(heater, False)
                cooling = await self._set_switch(cooler, True)
            else:
                # Zone neutre : arrêt progressif une fois la consigne atteinte
                if self.current_temp >= self.target_temp:
                    heating = await self._set_switch(heater, False)
                if self.current_temp <= self.target_temp:
                    cooling = await self._set_switch(cooler, False)

        # --- Régulation Hygrométrie ---
        if self.current_hum is not None:
            if self.current_hum < (self.target_hum - hum_hyst):
                dehumidifying = await self._set_switch(dehumidifier, False)
                humidifying = await self._set_switch(humidifier, True)
            elif self.current_hum > (self.target_hum + hum_hyst):
                humidifying = await self._set_switch(humidifier, False)
                dehumidifying = await self._set_switch(dehumidifier, True)
            else:
                if self.current_hum >= self.target_hum:
                    humidifying = await self._set_switch(humidifier, False)
                if self.current_hum <= self.target_hum:
                    dehumidifying = await self._set_switch(dehumidifier, False)

        # --- Ventilation de brassage si un actionneur est actif ---
        any_active = any([heating, cooling, humidifying, dehumidifying])
        if fan:
            await self._set_switch(fan, any_active)

        # Détermination de l'état principal du cycle
        if cooling:
            self.active_cycle = "cooling"
        elif heating:
            self.active_cycle = "heating"
        elif dehumidifying:
            self.active_cycle = "dehumidifying"
        elif humidifying:
            self.active_cycle = "humidifying"
        else:
            self.active_cycle = "idle"

        async_dispatcher_send(self.hass, self.signal_update)

    async def _async_log_env(self, _now: datetime) -> None:
        self._read_sensors()
        if self.current_temp is not None or self.current_hum is not None:
            await self.hass.async_add_executor_job(
                self.db.record_env, self.current_temp, self.current_hum
            )
            self.stats_24h = await self.hass.async_add_executor_job(self.db.get_env_stats_24h)
            async_dispatcher_send(self.hass, self.signal_update)

    async def _async_purge_history(self, _now: datetime) -> None:
        days = int(self._get_cfg(CONF_HISTORY_RETENTION_DAYS, DEFAULT_HISTORY_RETENTION_DAYS))
        await self.hass.async_add_executor_job(self.db.purge_old_env_history, days)

    async def async_refresh_db_cache(self) -> None:
        self.items_cache = await self.hass.async_add_executor_job(
            self.db.get_items_with_metrics, True
        )
        self.stats_24h = await self.hass.async_add_executor_job(self.db.get_env_stats_24h)
        async_dispatcher_send(self.hass, self.signal_update)

