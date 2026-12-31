"""Minimal ChargeLab driver API client (unofficial)."""
import asyncio
import copy
import json
import time
from urllib.parse import urlparse

import aiohttp

COGNITO = "https://cognito-idp.us-east-1.amazonaws.com/"
API = "https://api.chargelab.io/core/v1"
TIMEOUT = aiohttp.ClientTimeout(total=30)


class ChargeLabError(Exception):
    """API or network failure."""


class AuthError(ChargeLabError):
    """Sign-in or token refresh failed."""


class ChargeLab:
    def __init__(self, session, client_id, refresh_token=None, on_refresh=None):
        self.session = session
        self.client_id = client_id
        self.refresh_token = refresh_token
        self.on_refresh = on_refresh
        self.access_token = None
        self.expires = 0
        self._base = None
        self._schedule_lock = asyncio.Lock()

    async def _cognito(self, action, payload):
        headers = {
            "Content-Type": "application/x-amz-json-1.1",
            "X-Amz-Target": f"AWSCognitoIdentityProviderService.{action}",
        }
        try:
            async with self.session.post(COGNITO, data=json.dumps(payload),
                                         headers=headers, timeout=TIMEOUT) as r:
                data = await r.json(content_type=None)
                if r.status >= 500:
                    raise ChargeLabError(f"{action}: HTTP {r.status}")
                if r.status != 200:
                    raise AuthError(f"{action}: {data.get('__type')} {data.get('message')}")
                return data
        except (aiohttp.ClientError, TimeoutError) as err:
            raise ChargeLabError(str(err)) from err

    async def _answer(self, answer):
        """Reply to the current custom challenge, keeping the new session."""
        r = await self._cognito("RespondToAuthChallenge", {
            "ClientId": self.client_id, "ChallengeName": "CUSTOM_CHALLENGE",
            "Session": self._session, "ClientMetadata": {"isEmail": "true"},
            "ChallengeResponses": {"USERNAME": self._username, "ANSWER": answer}})
        self._session = r.get("Session")
        return r

    async def send_code(self, email):
        r = await self._cognito("InitiateAuth", {
            "AuthFlow": "CUSTOM_AUTH", "ClientId": self.client_id,
            "AuthParameters": {"USERNAME": email},
            "ClientMetadata": {"isEmail": "true"}})
        if r.get("ChallengeName") != "CUSTOM_CHALLENGE":
            raise AuthError(f"Unexpected challenge {r.get('ChallengeName')}")
        self._username = r.get("ChallengeParameters", {}).get("USERNAME", email)
        self._session = r["Session"]
        # Answering with the email address is what makes ChargeLab send the code.
        r = await self._answer(email)
        if r.get("ChallengeName") != "CUSTOM_CHALLENGE":
            raise AuthError("ChargeLab did not ask for a code")

    async def verify_code(self, code):
        r = await self._answer(code)
        if "AuthenticationResult" not in r:
            raise AuthError("Code rejected")
        self._store(r["AuthenticationResult"])

    def _store(self, result):
        self.access_token = result["AccessToken"]
        self.expires = time.time() + result.get("ExpiresIn", 3600) - 120
        new = result.get("RefreshToken")
        if new and new != self.refresh_token:
            self.refresh_token = new
            if self.on_refresh:
                self.on_refresh(new)

    async def _refresh(self):
        try:
            r = await self._cognito("GetTokensFromRefreshToken", {
                "ClientId": self.client_id, "RefreshToken": self.refresh_token})
        except AuthError:
            r = await self._cognito("InitiateAuth", {
                "AuthFlow": "REFRESH_TOKEN_AUTH", "ClientId": self.client_id,
                "AuthParameters": {"REFRESH_TOKEN": self.refresh_token}})
        self._store(r["AuthenticationResult"])

    async def _call(self, method, path, params=None, body=None, base=API, extra=None):
        if not self.access_token or time.time() >= self.expires:
            await self._refresh()
        try:
            async with self.session.request(
                    method, f"{base}/{path}",
                    params={**(params or {}), "role": "DRIVER"} if base == API else params,
                    json=body, timeout=TIMEOUT,
                    headers={"Authorization": f"Bearer {self.access_token}", **(extra or {})}) as r:
                text = await r.text()
                if r.status == 401:
                    self.access_token = None
                    raise AuthError("Token rejected")
                if r.status >= 400:
                    raise ChargeLabError(f"HTTP {r.status}: {text[:200]}")
                return json.loads(text) if text.strip() else {}
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise ChargeLabError(str(err)) from err

    async def charger(self, name):
        data = await self._call("GET", "chargers", {"filter_eq[name]": name})
        for item in data.get("entities") or []:
            if item.get("name", "").upper() == name.upper():
                return item
        raise ChargeLabError(f"No charger named {name} on this account")

    async def open_session(self, charger_id):
        data = await self._call("GET", "sessions", {"filter_eq[status]": "CHARGING"})
        return next((s for s in data.get("entities") or []
                     if s.get("chargerId") == charger_id), None)

    async def start(self, charger_id, port_id):
        await self._call("POST", "sessions", body={"chargerId": charger_id, "portId": port_id})

    async def stop(self, session_id):
        await self._call("POST", f"sessions/{session_id}/stop")

    async def _powerman_base(self):
        """Ask ChargeLab which server is live, as the phone app does."""
        if not self._base:
            try:
                async with self.session.get("https://api.chargelab.co/deployment/api",
                                            timeout=TIMEOUT) as r:
                    uri = (await r.json(content_type=None))["api_uri"].rstrip("/")
            except (aiohttp.ClientError, TimeoutError, ValueError, KeyError) as err:
                raise ChargeLabError(f"Server lookup failed: {err}") from err
            url = urlparse(uri)
            # The sign-in token only ever goes to a ChargeLab address over HTTPS.
            if url.scheme != "https" or not (url.hostname or "").endswith(
                    (".chargelab.io", ".chargelab.co")):
                raise ChargeLabError("Unexpected server address")
            self._base = uri
        return self._base

    async def schedule(self, charger_id, port_id):
        return await self._call("GET", f"powerman/schedules/{charger_id}/{port_id}",
                                base=await self._powerman_base())

    async def update_schedule(self, charger_id, port_id, day_type=None,
                              start=None, end=None, active=None):
        """Read the schedule, change only what was asked, and save it all back.

        day_type is WEEKDAY or WEEKEND; None changes the master on/off switch.
        """
        async with self._schedule_lock:
            current = await self.schedule(charger_id, port_id)
            if "subSchedules" not in current:
                raise ChargeLabError("Unexpected schedule data, nothing changed")
            new = copy.deepcopy(current)
            if day_type is None:
                new["active"] = active
            else:
                part = next((p for p in new["subSchedules"] if p["type"] == day_type), None)
                if part is None:
                    if start is None or end is None:
                        raise ChargeLabError("A new schedule needs a start and an end")
                    part = {"type": day_type, "active": True, "periods": []}
                    new["subSchedules"].append(part)
                if active is not None:
                    part["active"] = active
                if start is not None or end is not None:
                    periods = part.get("periods") or []
                    if len(periods) > 1 or (not periods and (start is None or end is None)):
                        raise ChargeLabError("Set this schedule in the app first")
                    period = periods[0] if periods else {}
                    if start is not None:
                        period["startTime"] = start.strftime("%H.%M")
                    if end is not None:
                        period["endTime"] = end.strftime("%H.%M")
                    part["periods"] = [period]
            if new != current:
                await self._call("PUT", f"powerman/schedules/{charger_id}/{port_id}",
                                 body=new, base=await self._powerman_base())

    async def history(self):
        """All completed sessions, and whether the list is complete."""
        base = await self._powerman_base()
        found, total = {}, 0
        for _ in range(50):
            data = await self._call("GET", "core/v1/completedTransactions", base=base,
                                    params={"role": "DRIVER", "limit": 100,
                                            "offset": len(found)})
            total = data.get("totalCount", 0)
            before = len(found)
            found.update({t["transactionId"]: t for t in data.get("entities") or []})
            if len(found) >= total or len(found) == before:
                break
        return list(found.values()), len(found) >= total

    async def power_blocked(self, charger_id, port_id):
        data = await self._call("GET", f"powerman/connectors/{charger_id}/{port_id}",
                                base=await self._powerman_base())
        return data.get("blockPower")

    async def set_power_block(self, charger_id, port_id, blocked):
        """Pause (True) or resume (False) power without ending the session."""
        await self._call("PATCH", f"powerman/connectors/{charger_id}/{port_id}",
                         body={"blockPower": blocked}, base=await self._powerman_base())
