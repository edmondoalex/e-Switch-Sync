from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, Context, callback
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval

from .const import DOMAIN, CONF_MASTER, CONF_SLAVE, CONF_SLAVES, CONF_VERIFY_DELAY, CONF_RESYNC_INTERVAL


@dataclass
class PairRuntime:
    unsub: callable | None
    unsub_interval: callable | None
    lock: asyncio.Lock
    last_ctx_id: str | None
    verify_task: asyncio.Task | None


def _onoff_or_none(hass: HomeAssistant, entity_id: str):
    st = hass.states.get(entity_id)
    if not st or st.state in ("unknown", "unavailable"):
        return None
    return st.state == "on"

def _entity_domain(entity_id: str) -> str:
    return entity_id.split('.', 1)[0] if entity_id and '.' in entity_id else "switch"


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    hass.data.setdefault(DOMAIN, {})
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    runtime = PairRuntime(None, None, asyncio.Lock(), None, None)
    hass.data[DOMAIN][entry.entry_id] = runtime

    master = entry.data.get(CONF_MASTER)
    slaves = entry.data.get(CONF_SLAVES) or ([entry.data.get(CONF_SLAVE)] if entry.data.get(CONF_SLAVE) else [])
    if isinstance(slaves, str):
        slaves = [slaves]
    slaves = [s for s in slaves if s]
    # de-dup preserving order
    seen=set(); slaves=[s for s in slaves if not (s in seen or seen.add(s))]
    if not master or not slaves:
        return False

    verify_delay = float(entry.data.get(CONF_VERIFY_DELAY, 1.0))
    resync_interval = float(entry.data.get(CONF_RESYNC_INTERVAL, 30.0))

    async def _set(entity_id, on):
        async with runtime.lock:
            ctx = Context()
            runtime.last_ctx_id = ctx.id
            await hass.services.async_call(
                _entity_domain(entity_id),
                "turn_on" if on else "turn_off",
                {"entity_id": entity_id},
                context=ctx,
                blocking=True,
            )

    async def _align(verify):
        desired = _onoff_or_none(hass, master)
        if desired is None:
            return
        for s in slaves:
            await _set(s, desired)
        if verify:
            await asyncio.sleep(verify_delay)
            desired = _onoff_or_none(hass, master)
            if desired is not None:
                for s in slaves:
                    await _set(s, desired)

    @callback
    def _event(ev):
        eid = ev.data.get("entity_id")
        if eid == master:
            hass.async_create_task(_align(True))
        elif eid in slaves:
            hass.async_create_task(_align(False))

    runtime.unsub = async_track_state_change_event(hass, [master, *slaves], _event)

    async def _initial(_=None):
        await _align(True)

    if hass.is_running:
        hass.async_create_task(_initial())
    else:
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _initial)

    if resync_interval > 0:
        runtime.unsub_interval = async_track_time_interval(
            hass, lambda _: hass.create_task(_align(False)), timedelta(seconds=resync_interval)
        )

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    rt = hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    if rt:
        if rt.unsub:
            rt.unsub()
        if rt.unsub_interval:
            rt.unsub_interval()
    return True
