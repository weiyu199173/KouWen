"""Narrow daily-weather forecast evidence for the explicitly authorized development test.

Not a general network tool, a geolocation service or a task authorization.
The caller owns the one-use task/revision reservation and final publication gate.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import http.client
import json
import math
import ssl
import time
from urllib.parse import urlencode


_ORIGIN = "https://api.open-meteo.com"
_HOST = "api.open-meteo.com"
_SOURCE = "https://open-meteo.com/"
_FIXTURE_SOURCE = "fixture:open-meteo"
_ZONE = "Asia/Shanghai"
_UTC8 = timezone(timedelta(hours=8))
# Fixed, approximate city-centre WGS84 coordinates for the limited approved
# test only: never accept device coordinates or arbitrary model-built URLs.
_CITIES = {
    "beijing": ("北京", 39.9042, 116.4074, 3),
    "shanghai": ("上海", 31.2304, 121.4737, 1),
}
_CODES = frozenset((0, 1, 2, 3, 45, 48, 51, 53, 55, 56, 57, 61, 63, 65,
                    66, 67, 71, 73, 75, 77, 80, 81, 82, 85, 86, 95, 96, 97, 99))
_MAX_BODY = 16 * 1024
_UNITS = {"time": "iso8601", "temperature_2m_min": "°C",
          "temperature_2m_max": "°C", "weather_code": "wmo code"}


def _url(city, target):
    _, lat, lon, _ = _CITIES[city]
    return _ORIGIN + "/v1/forecast?" + urlencode({
        "latitude": lat, "longitude": lon,
        "daily": "weather_code,temperature_2m_max,temperature_2m_min",
        "temperature_unit": "celsius", "timezone": _ZONE,
        "timeformat": "iso8601", "start_date": target.isoformat(),
        "end_date": target.isoformat(),
    })


class WeatherUnavailable(RuntimeError):
    """A fixed safe reason; never expose remote text, headers or exceptions."""

    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)


@dataclass(frozen=True)
class WeatherResponse:
    status: int
    content_type: str
    body: bytes


def _require_current(current):
    try:
        approved = current() is True
    except Exception:
        approved = False
    if not approved:
        raise WeatherUnavailable("stale_or_unapproved")


def _https_get(city, target, current):
    # No user-controlled URL, proxy, headers, authentication, cookies,
    # follow-redirect or retry path. Default verified TLS; direct HTTPS.
    url = _url(city, target)
    _require_current(current)
    end = time.monotonic() + 8.0

    def check():
        _require_current(current)
        if time.monotonic() >= end:
            raise WeatherUnavailable("transport_timeout")

    conn = http.client.HTTPSConnection(_HOST, 443, timeout=3.0,
                                      context=ssl.create_default_context())
    try:
        conn.connect()
        # Connecting can block: never send the old city if the user has
        # changed the task while DNS/TLS was in progress.
        check()
        conn.request("GET", url[len(_ORIGIN):], headers={
            "Accept": "application/json", "Accept-Encoding": "identity",
            "Connection": "close", "Cache-Control": "no-cache",
        })
        with conn.getresponse() as response:
            check()
            if response.status != 200:
                # In particular 3xx, 429 and failures are never followed/retried.
                return WeatherResponse(response.status, "", b"")
            content_type = response.getheader("Content-Type", "")
            encoding = response.getheader("Content-Encoding", "identity")
            length = response.getheader("Content-Length")
            if encoding.lower() != "identity":
                raise WeatherUnavailable("invalid_response")
            if length is not None:
                if not length.isascii() or not length.isdecimal() or len(length) > 6:
                    raise WeatherUnavailable("invalid_response")
                declared = int(length)
                if declared > _MAX_BODY:
                    raise WeatherUnavailable("invalid_response")
            else:
                declared = None
            body = bytearray()
            while True:
                check()
                chunk = response.read1(min(4096, _MAX_BODY + 1 - len(body)))
                if not chunk:
                    break
                body.extend(chunk)
                if len(body) > _MAX_BODY:
                    raise WeatherUnavailable("invalid_response")
            check()
            if declared is not None and len(body) != declared:
                raise WeatherUnavailable("invalid_response")
            return WeatherResponse(200, content_type, bytes(body))
    finally:
        conn.close()


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate")
        result[key] = value
    return result


def _not_number(_):
    raise ValueError("non-finite")


def _between(value, lower, upper):
    return type(value) in (int, float) and lower <= value <= upper and math.isfinite(value)


def _require_session_date(session_date, now):
    # The relative date is frozen by the trusted session owner, not by the
    # model. If the session crosses local midnight, ask anew rather than silently
    # reinterpret "tomorrow" or "three days from now".
    try:
        instant = now()
        if not isinstance(instant, datetime) or instant.utcoffset() is None:
            raise ValueError("clock")
        local = instant.astimezone(_UTC8).date()
    except Exception:
        raise WeatherUnavailable("clock_unavailable") from None
    if type(session_date) is not date or session_date != local:
        raise WeatherUnavailable("stale_session_date")


def _one(series):
    if type(series) is not list or len(series) != 1:
        raise ValueError("series")
    return series[0]


def _validated(city, target, response, source):
    if type(response) is not WeatherResponse or type(response.status) is not int:
        raise WeatherUnavailable("invalid_response")
    if response.status != 200:
        raise WeatherUnavailable("provider_unavailable")
    if (type(response.content_type) is not str
            or response.content_type.split(";", 1)[0].strip().lower() != "application/json"
            or type(response.body) is not bytes or not 0 < len(response.body) <= _MAX_BODY):
        raise WeatherUnavailable("invalid_response")
    try:
        data = json.loads(response.body.decode("utf-8"), object_pairs_hook=_object,
                          parse_constant=_not_number)
        if type(data) is not dict or "error" in data:
            raise ValueError("envelope")
        label, lat, lon, _ = _CITIES[city]
        # Returned coordinates are a model grid cell, not the exact requested
        # point. Allow a nearby cell, never the other city's forecast.
        if (not _between(data.get("latitude"), lat - .35, lat + .35)
                or not _between(data.get("longitude"), lon - .35, lon + .35)
                or data.get("timezone") != _ZONE
                or type(data.get("utc_offset_seconds")) is not int
                or data["utc_offset_seconds"] != 28800):
            raise ValueError("location")
        facts, units = data.get("daily"), data.get("daily_units")
        if type(facts) is not dict or type(units) is not dict or units != _UNITS:
            raise ValueError("units")
        forecast_date = _one(facts.get("time"))
        minimum = _one(facts.get("temperature_2m_min"))
        maximum = _one(facts.get("temperature_2m_max"))
        code = _one(facts.get("weather_code"))
        if (type(forecast_date) is not str or forecast_date != target.isoformat()
                or not _between(minimum, -90, 65)
                or not _between(maximum, minimum, 65)
                or type(code) is not int or code not in _CODES):
            raise ValueError("fact")
        return {"city": city, "cityLabel": label, "forecastDate": forecast_date,
                "timezone": _ZONE, "minTemperatureC": minimum,
                "maxTemperatureC": maximum, "weatherCode": code, "source": source}
    except Exception:
        raise WeatherUnavailable("invalid_response") from None


def forecast_weather(city, days_ahead, *, session_date, current,
                     transport=None, allow_network=False,
                     now=lambda: datetime.now(timezone.utc)):
    """Read one model day forecast, or raise a fixed WeatherUnavailable.

    The caller must reserve one request under its exact live task/revision.
    A true allow_network must only be provided by that already-approved owner.
    Explicitly injected development transport is always labelled fixture.
    """
    if type(city) is not str or city not in _CITIES:
        raise WeatherUnavailable("unsupported_city")
    if type(days_ahead) is not int or days_ahead != _CITIES[city][3]:
        raise WeatherUnavailable("unsupported_day")
    if type(allow_network) is not bool or (allow_network and transport is not None):
        raise WeatherUnavailable("invalid_request")
    _require_current(current)
    _require_session_date(session_date, now)
    if transport is None and not allow_network:
        raise WeatherUnavailable("network_not_authorized")
    target = session_date + timedelta(days=days_ahead)

    def active():
        # Also revalidate the day before writing the actual GET after connect.
        _require_session_date(session_date, now)
        return current() is True

    try:
        response = (_https_get(city, target, active) if transport is None
                    else transport(_url(city, target), active))
    except WeatherUnavailable:
        raise
    except Exception:
        raise WeatherUnavailable("transport_failed") from None
    _require_current(current)
    _require_session_date(session_date, now)
    result = _validated(city, target, response, _SOURCE if transport is None else _FIXTURE_SOURCE)
    _require_current(current)
    _require_session_date(session_date, now)
    return result
