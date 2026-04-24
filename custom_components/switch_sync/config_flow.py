from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.selector import EntitySelector, EntitySelectorConfig

from .const import (
    DOMAIN,
    CONF_NAME,
    CONF_MASTER,
    CONF_SLAVE,  # backward-compat if an old entry exists
    CONF_SLAVES,
    CONF_CREATE_VIRTUAL,
    CONF_VERIFY_DELAY,
    CONF_RESYNC_INTERVAL,
    DEFAULT_NAME,
    DEFAULT_CREATE_VIRTUAL,
    DEFAULT_VERIFY_DELAY,
    DEFAULT_RESYNC_INTERVAL,
)


def _schema(defaults: dict | None = None) -> vol.Schema:
    defaults = defaults or {}

    # Backward compat: if old "slave" exists in defaults, use it as initial value.
    slaves_default = defaults.get(CONF_SLAVES)
    if slaves_default is None:
        old = defaults.get(CONF_SLAVE)
        slaves_default = [old] if old else []

    return vol.Schema(
        {
            vol.Optional(CONF_NAME, default=defaults.get(CONF_NAME, DEFAULT_NAME)): str,
            vol.Required(CONF_MASTER, default=defaults.get(CONF_MASTER, "")): EntitySelector(
                EntitySelectorConfig(domain=["switch", "light"])
            ),
            vol.Optional(CONF_SLAVES, default=slaves_default): EntitySelector(
                EntitySelectorConfig(domain=["switch", "light"], multiple=True)
            ),
            vol.Optional(
                CONF_CREATE_VIRTUAL, default=defaults.get(CONF_CREATE_VIRTUAL, DEFAULT_CREATE_VIRTUAL)
            ): bool,
            vol.Optional(CONF_VERIFY_DELAY, default=defaults.get(CONF_VERIFY_DELAY, DEFAULT_VERIFY_DELAY)): vol.Coerce(
                float
            ),
            vol.Optional(
                CONF_RESYNC_INTERVAL, default=defaults.get(CONF_RESYNC_INTERVAL, DEFAULT_RESYNC_INTERVAL)
            ): vol.Coerce(float),
        }
    )


def _normalize_slaves(user_input: dict) -> list[str]:
    slaves = user_input.get(CONF_SLAVES)
    if not slaves:
        old = user_input.get(CONF_SLAVE)
        slaves = [old] if old else []
    if isinstance(slaves, str):
        slaves = [slaves]
    slaves = [s for s in slaves if s]
    # de-dup preserving order
    seen: set[str] = set()
    out: list[str] = []
    for s in slaves:
        if s not in seen:
            seen.add(s)
            out.append(s)
    return out


class SwitchSyncConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors: dict[str, str] = {}
        if user_input is not None:
            slaves = _normalize_slaves(user_input)
            master = user_input.get(CONF_MASTER)

            if not slaves:
                errors["base"] = "no_slaves"
            elif master in slaves:
                errors["base"] = "same_entity"
            else:
                user_input[CONF_SLAVES] = slaves
                user_input.pop(CONF_SLAVE, None)  # avoid keeping legacy key in new entries
                return self.async_create_entry(
                    title=user_input.get(CONF_NAME, DEFAULT_NAME),
                    data=user_input,
                )

        return self.async_show_form(step_id="user", data_schema=_schema(), errors=errors)

    @staticmethod
    def async_get_options_flow(config_entry):
        return SwitchSyncOptionsFlow()


class SwitchSyncOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        data = dict(self.config_entry.data)

        current = {
            CONF_NAME: data.get(CONF_NAME, DEFAULT_NAME),
            CONF_MASTER: data.get(CONF_MASTER, ""),
            CONF_SLAVES: data.get(CONF_SLAVES) or ([data.get(CONF_SLAVE)] if data.get(CONF_SLAVE) else []),
            CONF_CREATE_VIRTUAL: data.get(CONF_CREATE_VIRTUAL, DEFAULT_CREATE_VIRTUAL),
            CONF_VERIFY_DELAY: float(data.get(CONF_VERIFY_DELAY, DEFAULT_VERIFY_DELAY)),
            CONF_RESYNC_INTERVAL: float(data.get(CONF_RESYNC_INTERVAL, DEFAULT_RESYNC_INTERVAL)),
        }

        errors: dict[str, str] = {}
        if user_input is not None:
            slaves = _normalize_slaves(user_input)
            master = user_input.get(CONF_MASTER)

            if not slaves:
                errors["base"] = "no_slaves"
            elif master in slaves:
                errors["base"] = "same_entity"
            else:
                user_input[CONF_SLAVES] = slaves
                user_input.pop(CONF_SLAVE, None)

                self.hass.config_entries.async_update_entry(
                    self.config_entry,
                    title=user_input.get(CONF_NAME, DEFAULT_NAME),
                    data={**data, **user_input},
                )
                await self.hass.config_entries.async_reload(self.config_entry.entry_id)
                return self.async_create_entry(title="", data={})

        return self.async_show_form(step_id="init", data_schema=_schema(current), errors=errors)
