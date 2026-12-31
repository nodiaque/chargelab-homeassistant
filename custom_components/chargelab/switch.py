from homeassistant.components.switch import SwitchEntity
from homeassistant.exceptions import HomeAssistantError

from .api import ChargeLabError
from .entity import ChargeLabEntity, ScheduleEntity


async def async_setup_entry(hass, entry, async_add_entities):
    api, coordinator = entry.runtime_data
    async_add_entities([ChargingSwitch(api, coordinator, entry)] + [
        ScheduleSwitch(api, coordinator, entry, key, day, name) for key, day, name in (
            ("schedule", None, "Schedule"),
            ("weekday_schedule", "WEEKDAY", "Weekday schedule"),
            ("weekend_schedule", "WEEKEND", "Weekend schedule"))])


def idle(session):
    return (session.get("stopInitiated") is True
            or session.get("idleFeeStatus") in ("GRACE_PERIOD", "IMPOSED"))


class ChargingSwitch(ChargeLabEntity, SwitchEntity):
    _attr_name = "Charging"

    def __init__(self, api, coordinator, entry):
        super().__init__(coordinator, entry, "charging")
        self.api = api

    @property
    def is_on(self):
        session = self.coordinator.data["session"]
        return bool(session) and not idle(session)

    async def async_turn_on(self, **kwargs):
        charger = self.coordinator.data["charger"]
        session = self.coordinator.data["session"]
        if session and not idle(session):
            return
        ports = charger.get("ports") or []
        if not ports:
            raise HomeAssistantError("ChargeLab lists no ports for this charger")
        if any(p.get("status") == "SESSION" for p in ports):
            raise HomeAssistantError(
                "ChargeLab still holds the stopped session. Unplug the car and plug it "
                "back in to charge again.")
        port = next((p for p in ports if str(p.get("status")).upper()
                     in ("AVAILABLE", "PREPARING")), ports[0])
        try:
            if session:
                await self.api.stop(session["sessionId"])
            await self.api.start(charger["chargerId"], port["portId"])
        except ChargeLabError as err:
            raise HomeAssistantError(str(err)) from err
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs):
        session = self.coordinator.data["session"]
        if not session:
            return
        try:
            await self.api.stop(session["sessionId"])
        except ChargeLabError as err:
            raise HomeAssistantError(str(err)) from err
        await self.coordinator.async_request_refresh()


class ScheduleSwitch(ScheduleEntity, SwitchEntity):
    @property
    def is_on(self):
        return bool((self.part or {}).get("active"))

    async def async_turn_on(self, **kwargs):
        await self.change(active=True)

    async def async_turn_off(self, **kwargs):
        await self.change(active=False)
