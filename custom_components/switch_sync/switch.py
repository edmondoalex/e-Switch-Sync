from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, Context
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    DOMAIN,
    CONF_NAME,
    CONF_MASTER,
    CONF_CREATE_VIRTUAL,
    DEFAULT_NAME,
    DEFAULT_CREATE_VIRTUAL,
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    if not entry.data.get(CONF_CREATE_VIRTUAL, DEFAULT_CREATE_VIRTUAL):
        return
    async_add_entities([MasterVirtualSwitch(hass, entry)], True)


def _entity_domain(entity_id: str) -> str:
    return entity_id.split('.', 1)[0] if entity_id and '.' in entity_id else "switch"


class MasterVirtualSwitch(SwitchEntity):
    _attr_has_entity_name = True

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self._attr_name = entry.data.get(CONF_NAME, DEFAULT_NAME)
        self._attr_unique_id = f"{DOMAIN}_{entry.entry_id}"
        self.master = entry.data.get(CONF_MASTER)
        self._is_on: bool | None = None

    @property
    def is_on(self) -> bool | None:
        return self._is_on

    async def async_added_to_hass(self) -> None:
        self._refresh()
        self.async_write_ha_state()

    def _refresh(self) -> None:
        st = self.hass.states.get(self.master) if self.master else None
        self._is_on = (st is not None and st.state == "on")

    async def async_turn_on(self, **kwargs) -> None:
        await self._set_master(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set_master(False)

    async def _set_master(self, on: bool) -> None:
        if not self.master:
            return
        ctx = Context()
        await self.hass.services.async_call(
            _entity_domain(self.master),
            "turn_on" if on else "turn_off",
            {"entity_id": self.master},
            context=ctx,
            blocking=True,
        )
        self._is_on = on
        self.async_write_ha_state()
