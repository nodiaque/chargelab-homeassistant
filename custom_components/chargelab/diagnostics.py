"""Diagnostics that are safe to attach to a public issue.

Only the fields named here are included. Anything else ChargeLab sends, now or
later, stays out. Nothing is requested from ChargeLab.
"""
CHARGER = ("model",)
PORT = ("status", "maxPowerKilowatts")
SESSION = ("startedVia", "stopInitiated")
TOTALS = ("consumedEnergyKilowattHours", "pluggedInTimeSeconds")
PERIOD = ("startTime", "endTime")


def pick(source, keys):
    """The named fields of an object, if they hold a plain value."""
    source = source if isinstance(source, dict) else {}
    return {key: source[key] for key in keys
            if isinstance(source.get(key), (str, int, float, bool))}


def schedule_info(schedule):
    if not schedule:
        return None
    return {**pick(schedule, ("active",)), "subSchedules": [
        {**pick(part, ("type", "active")),
         "periods": [pick(period, PERIOD) for period in part.get("periods") or []]}
        for part in schedule.get("subSchedules") or []]}


async def async_get_config_entry_diagnostics(hass, entry):
    _, coordinator = entry.runtime_data
    data = coordinator.data
    session = data["session"]
    error = coordinator.last_exception
    return {
        "last_update": {"success": coordinator.last_update_success,
                        # The message can quote ChargeLab's answer, so only its type is given.
                        "error": type(error).__name__ if error else None},
        "charger": {**pick(data["charger"], CHARGER),
                    "ports": [pick(port, PORT) for port in data["charger"].get("ports") or []]},
        "open_session": {**pick(session, SESSION),
                         "runningTotals": pick(session.get("runningTotals"), TOTALS)}
        if session else None,
        "schedule": schedule_info(data["schedule"]),
        "power_blocked": data["blocked"],
        "history": {"fetched": len(data["history"] or []), "complete": data["complete"]},
    }
