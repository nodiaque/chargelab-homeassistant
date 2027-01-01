from datetime import datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass

from homeassistant.util import dt as dt_util

from .entity import ChargeLabEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data[1]
    async_add_entities([StatusSensor(coordinator, entry, "status"),
                        EnergySensor(coordinator, entry, "energy"),
                        PluggedTimeSensor(coordinator, entry, "plugged_time"),
                        StartSensor(coordinator, entry, "session_start"),
                        StartedViaSensor(coordinator, entry, "started_via"),
                        MaxPowerSensor(coordinator, entry, "max_power")] + [
        HistorySensor(coordinator, entry, key) for key in HISTORY] + [
        LastSessionSensor(coordinator, entry, "last_session")])


class StatusSensor(ChargeLabEntity, SensorEntity):
    _attr_name = "Status"

    @property
    def native_value(self):
        ports = self.coordinator.data["charger"].get("ports") or [{}]
        return ports[0].get("status")


class EnergySensor(ChargeLabEntity, SensorEntity):
    _attr_name = "Session energy"
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = "kWh"

    @property
    def native_value(self):
        session = self.coordinator.data["session"]
        if not session:
            return 0
        return (session.get("runningTotals") or {}).get("consumedEnergyKilowattHours", 0)


class PluggedTimeSensor(ChargeLabEntity, SensorEntity):
    _attr_name = "Current session time"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = "s"

    @property
    def native_value(self):
        session = self.coordinator.data["session"] or {}
        return (session.get("runningTotals") or {}).get("pluggedInTimeSeconds")


class StartSensor(ChargeLabEntity, SensorEntity):
    _attr_name = "Session start"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self):
        created = (self.coordinator.data["session"] or {}).get("createTime")
        # ChargeLab appends a zone name in brackets, which Python cannot parse.
        return datetime.fromisoformat(created.split("[")[0]) if created else None


class StartedViaSensor(ChargeLabEntity, SensorEntity):
    _attr_name = "Started by"

    @property
    def native_value(self):
        return (self.coordinator.data["session"] or {}).get("startedVia")


class MaxPowerSensor(ChargeLabEntity, SensorEntity):
    _attr_name = "Maximum power"
    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = "kW"

    @property
    def native_value(self):
        ports = self.coordinator.data["charger"].get("ports") or [{}]
        return ports[0].get("maxPowerKilowatts")


# key: (name, unit, device class, this month only)
HISTORY = {
    "month_energy": ("Energy this month", "kWh", SensorDeviceClass.ENERGY, True),
    "month_time": ("Plugged-in time this month", "h", SensorDeviceClass.DURATION, True),
    "month_sessions": ("Sessions this month", None, None, True),
    "month_cost": ("Estimated cost this month", None, SensorDeviceClass.MONETARY, True),
    "total_energy": ("Energy all time", "kWh", SensorDeviceClass.ENERGY, False),
    "total_sessions": ("Sessions all time", None, None, False),
}


class HistorySensor(ChargeLabEntity, SensorEntity):
    def __init__(self, coordinator, entry, key):
        super().__init__(coordinator, entry, key)
        self.key = key
        name, unit, device_class, self.monthly = HISTORY[key]
        self._attr_name = name
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = device_class
        if device_class == SensorDeviceClass.ENERGY:
            self._attr_state_class = SensorStateClass.TOTAL_INCREASING

    @property
    def native_unit_of_measurement(self):
        if self.device_class == SensorDeviceClass.MONETARY:
            return self.hass.config.currency
        return self._attr_native_unit_of_measurement

    @property
    def available(self):
        # A partial list would give wrong totals, so show nothing instead.
        return super().available and self.coordinator.data["complete"]

    @property
    def native_value(self):
        items = self.coordinator.data["history"] or []
        if self.monthly:
            now = dt_util.now()
            items = [t for t in items
                     if (s := dt_util.as_local(datetime.fromisoformat(
                         t["startTime"].split("[")[0]))).year == now.year
                     and s.month == now.month]
        if self.key.endswith("sessions"):
            return len(items)
        if self.key == "month_time":
            return round(sum(t.get("pluggedInTimeSeconds", 0) for t in items) / 3600, 2)
        energy = sum(t.get("consumedEnergyKilowattHours", 0) for t in items)
        if self.key == "month_cost":
            return round(energy * getattr(self.coordinator, "rate", 0.11), 2)
        return round(energy, 3)


class LastSessionSensor(ChargeLabEntity, SensorEntity):
    _attr_name = "Last session energy"
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = "kWh"

    @property
    def last(self):
        items = self.coordinator.data["history"] or []
        return max(items, default=None,
                   key=lambda t: datetime.fromisoformat(t["startTime"].split("[")[0]))

    @property
    def available(self):
        return super().available and self.coordinator.data["complete"]

    @property
    def native_value(self):
        return (self.last or {}).get("consumedEnergyKilowattHours")

    @property
    def extra_state_attributes(self):
        last = self.last
        if not last:
            return None
        return {"start": last.get("startTime"), "stop": last.get("stopTime"),
                "plugged_in_hours": round(last.get("pluggedInTimeSeconds", 0) / 3600, 2),
                "estimated_cost": round(last.get("consumedEnergyKilowattHours", 0)
                                        * getattr(self.coordinator, "rate", 0.11), 2)}
