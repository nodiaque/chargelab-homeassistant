import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import AuthError, ChargeLab, ChargeLabError


class ChargeLabFlow(config_entries.ConfigFlow, domain="chargelab"):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            self._info = user_input
            client_id = user_input["client_id"].strip()
            self._api = ChargeLab(async_get_clientsession(self.hass), client_id)
            try:
                await self._api.send_code(user_input["email"].strip())
                return await self.async_step_code()
            except ChargeLabError as err:
                errors["base"] = "failed"
                self._error = str(err)
        return self.async_show_form(
            step_id="user", errors=errors,
            description_placeholders={"error": getattr(self, "_error", "")},
            data_schema=vol.Schema({
                vol.Required("email"): str,
                vol.Required("charger"): str,
                vol.Required("client_id", default="70ecu0f57h1e5n9cg7vitjqtqs"): str}))

    async def async_step_code(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                await self._api.verify_code(user_input["code"].strip())
                name = self._info["charger"].strip().upper()
                await self._api.charger(name)
            except (AuthError, ChargeLabError) as err:
                errors["base"] = "failed"
                self._error = str(err)
            else:
                data = {"charger": name, "client_id": self._api.client_id,
                        "refresh_token": self._api.refresh_token}
                await self.async_set_unique_id(name)
                if self.source == config_entries.SOURCE_REAUTH:
                    return self.async_update_reload_and_abort(
                        self._get_reauth_entry(), data=data)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=name, data=data)
        return self.async_show_form(
            step_id="code", errors=errors,
            description_placeholders={"error": getattr(self, "_error", "")},
            data_schema=vol.Schema({vol.Required("code"): str}))

    async def async_step_reauth(self, entry_data):
        return await self.async_step_user()
