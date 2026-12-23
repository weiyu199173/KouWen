"""Fixed synthetic Open-Meteo envelopes; no actual provider calls."""
from datetime import date, datetime, timezone
import json
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from .weather_readback import WeatherResponse, WeatherUnavailable, forecast_weather


NOW = datetime(2026, 1, 2, 4, 7, tzinfo=timezone.utc)
BASE = date(2026, 1, 2)


def sample(city="beijing"):
    lat, lon = (39.91, 116.4) if city == "beijing" else (31.23, 121.47)
    return {"latitude": lat, "longitude": lon, "utc_offset_seconds": 28800,
            "timezone": "Asia/Shanghai", "daily_units": {
                "time": "iso8601", "temperature_2m_min": "°C",
                "temperature_2m_max": "°C", "weather_code": "wmo code"},
            "daily": {"time": ["2026-01-05" if city == "beijing" else "2026-01-03"],
                      "temperature_2m_min": [-1.2 if city == "beijing" else 8],
                      "temperature_2m_max": [6 if city == "beijing" else 12],
                      "weather_code": [3]}}


def packet(data=None, *, status=200, mime="application/json"):
    return WeatherResponse(status, mime, json.dumps(sample() if data is None else data).encode())


def read(city="beijing", days_ahead=None, **kwargs):
    if days_ahead is None:
        days_ahead = 1 if city == "shanghai" else 3
    params = dict(session_date=BASE, current=lambda: True, now=lambda: NOW)
    params.update(kwargs)
    return forecast_weather(city, days_ahead, **params)


class WeatherContract(unittest.TestCase):
    def assert_denied(self, reason, **kwargs):
        with self.assertRaises(WeatherUnavailable) as caught:
            read(**kwargs)
        self.assertEqual(str(caught.exception), reason)
        self.assertEqual(caught.exception.reason, reason)

    def test_two_fixed_cities_and_whitelist_only(self):
        for city, label in (("beijing", "北京"), ("shanghai", "上海")):
            receiver = Mock(return_value=packet(sample(city)))
            result = read(city, transport=receiver)
            self.assertEqual(result, {"city": city, "cityLabel": label,
                "forecastDate": sample(city)["daily"]["time"][0], "timezone": "Asia/Shanghai",
                "minTemperatureC": sample(city)["daily"]["temperature_2m_min"][0],
                "maxTemperatureC": sample(city)["daily"]["temperature_2m_max"][0],
                "weatherCode": 3, "source": "fixture:open-meteo"})
            receiver.assert_called_once()
            url = urlsplit(receiver.call_args.args[0])
            self.assertEqual((url.scheme, url.netloc, url.path, url.fragment),
                             ("https", "api.open-meteo.com", "/v1/forecast", ""))
            query = parse_qs(url.query, strict_parsing=True)
            self.assertEqual(query, {
                "latitude": ["39.9042" if city == "beijing" else "31.2304"],
                "longitude": ["116.4074" if city == "beijing" else "121.4737"],
                "daily": ["weather_code,temperature_2m_max,temperature_2m_min"],
                "temperature_unit": ["celsius"],
                "timezone": ["Asia/Shanghai"], "timeformat": ["iso8601"],
                "start_date": sample(city)["daily"]["time"],
                "end_date": sample(city)["daily"]["time"]})

    def test_denied_by_default_bad_city_or_permission(self):
        with patch("desktop.assistant.weather_readback.http.client.HTTPSConnection") as wire:
            self.assert_denied("network_not_authorized")
            for city in (None, True, "Beijing", "北京", "shanghai&apikey=X", "", "http://x"):
                self.assert_denied("unsupported_city", city=city, allow_network=True)
            for city, days in (("beijing", 1), ("shanghai", 3), ("beijing", 3.0),
                               ("shanghai", True), ("beijing", "3")):
                self.assert_denied("unsupported_day", city=city, days_ahead=days, allow_network=True)
            for value in (False, 1, None, "yes"):
                self.assert_denied("stale_or_unapproved", current=lambda: value, allow_network=True)
            self.assert_denied("invalid_request", allow_network=1)
            self.assert_denied("invalid_request", allow_network=True, transport=Mock())
            wire.assert_not_called()

    def test_current_task_changes_while_receiver_pending(self):
        alive = True
        def receiver(url, current):
            nonlocal alive
            self.assertTrue(current())
            alive = False
            return packet()
        self.assert_denied("stale_or_unapproved", transport=receiver, current=lambda: alive)

    def test_no_old_city_or_nonmatching_location_and_units(self):
        self.assert_denied("invalid_response", transport=lambda *_: packet(sample("shanghai")))
        for key, value in (("latitude", True), ("longitude", "116.4"),
                           ("longitude", 115.9), ("utc_offset_seconds", 0),
                           ("timezone", "GMT"), ("daily_units", {})):
            data = sample()
            data[key] = value
            self.assert_denied("invalid_response", transport=lambda *_: packet(data))
        for value in ("°F", "kelvin", ""):
            data = sample()
            data["daily_units"]["temperature_2m_min"] = value
            self.assert_denied("invalid_response", transport=lambda *_: packet(data))

    def test_only_exact_forecast_day_and_one_element(self):
        for when in ("2026-01-02", "2026-01-03", "2026-01-04", "2026-01-06",
                     "2026-02-30", "2026-01-05T00:00"):
            data = sample()
            data["daily"]["time"] = [when]
            self.assert_denied("invalid_response", transport=lambda *_: packet(data))
        for field in sample()["daily"]:
            for form in ([], [None], [1, 2], "not-array"):
                data = sample()
                data["daily"][field] = form
                self.assert_denied("invalid_response", transport=lambda *_: packet(data))
        self.assert_denied("invalid_response", transport=lambda *_: packet({"current": {}}))

    def test_session_date_local_and_midnight_no_silent_recalculation(self):
        self.assert_denied("clock_unavailable", now=lambda: NOW.replace(tzinfo=None),
                           transport=Mock())
        stale = Mock(return_value=packet())
        for base in (date(2026,1,1), "2026-01-02", NOW, None):
            self.assert_denied("stale_session_date", session_date=base, transport=stale)
        stale.assert_not_called()
        instants = iter((NOW, datetime(2026,1,2,16,0,tzinfo=timezone.utc)))
        self.assert_denied("stale_session_date", now=lambda: next(instants),
                           transport=lambda *_: packet())

    def test_month_rollover_computed_from_local_day(self):
        data = sample("shanghai")
        data["daily"]["time"] = ["2027-01-01"]
        receiver = Mock(return_value=packet(data))
        r = read("shanghai", session_date=date(2026,12,31),
                 now=lambda: datetime(2026,12,30,16,1,tzinfo=timezone.utc), transport=receiver)
        self.assertEqual(r["forecastDate"], "2027-01-01")
        self.assertEqual(parse_qs(urlsplit(receiver.call_args.args[0]).query)["start_date"], ["2027-01-01"])

    def test_invalid_numeric_data(self):
        for field, value in (("temperature_2m_min", True), ("temperature_2m_min", None),
                             ("temperature_2m_max", float("nan")), ("temperature_2m_max", 100),
                             ("temperature_2m_min", 20), ("weather_code", True),
                             ("weather_code", 17), ("weather_code", 3.0)):
            data = sample()
            data["daily"][field] = [value]
            self.assert_denied("invalid_response", transport=lambda *_: packet(data))

    def test_no_remote_strings_or_retry(self):
        for response in (WeatherResponse(200, "text/html", b"<html>"),
                         WeatherResponse(200, "application/json", b"{}"),
                         WeatherResponse(200, "application/json", b"x"*16385),
                         WeatherResponse(200, "application/json", b'{"a":1,"a":2}'),
                         packet({"error": True, "reason": "do not expose this or send key"}),
                         WeatherResponse(302, "", b"private"), WeatherResponse(429, "", b"private"),
                         WeatherResponse(503, "", b"private")):
            receiver = Mock(return_value=response)
            self.assert_denied("invalid_response" if response.status == 200 else "provider_unavailable",
                               transport=receiver)
            receiver.assert_called_once()
        self.assert_denied("transport_failed", transport=Mock(side_effect=ValueError("private error")))


class DirectWireContract(unittest.TestCase):
    """Assert the exact real transport code path via one synthetic HTTPSConnection."""

    def setup_wire(self, status=200, chunks=None, extra=None):
        conn = Mock()
        response = Mock()
        response.status = status
        data = packet().body
        headers = {"Content-Type": "application/json; charset=utf-8",
                   "Content-Encoding": "identity", "Content-Length": str(len(data))}
        headers.update(extra or {})
        response.getheader.side_effect = lambda name, default=None: headers.get(name, default)
        response.read1.side_effect = [data, b""] if chunks is None else chunks
        conn.getresponse.return_value.__enter__ = Mock(return_value=response)
        conn.getresponse.return_value.__exit__ = Mock(return_value=False)
        return conn, response

    def test_single_verified_tls_get_no_cookie_proxy_or_other_url(self):
        conn, response = self.setup_wire()
        with patch("desktop.assistant.weather_readback.http.client.HTTPSConnection", return_value=conn) as wire:
            result = read(allow_network=True)
        self.assertEqual(result["source"], "https://open-meteo.com/")
        wire.assert_called_once()
        self.assertEqual(wire.call_args.args, ("api.open-meteo.com", 443))
        context = wire.call_args.kwargs["context"]
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode.name, "CERT_REQUIRED")
        conn.connect.assert_called_once()
        conn.request.assert_called_once()
        self.assertEqual(conn.request.call_args.args[0], "GET")
        self.assertTrue(conn.request.call_args.args[1].startswith("/v1/forecast?"))
        self.assertEqual(set(conn.request.call_args.kwargs["headers"]),
                         {"Accept", "Accept-Encoding", "Connection", "Cache-Control"})
        conn.close.assert_called_once()

    def test_redirect_never_followed_and_429_no_retry(self):
        for status in (301, 302, 307, 308, 429, 503):
            conn, response = self.setup_wire(status, extra={"Location": "https://not-approved.invalid/"})
            with patch("desktop.assistant.weather_readback.http.client.HTTPSConnection",
                       return_value=conn) as wire:
                with self.assertRaisesRegex(WeatherUnavailable, "^provider_unavailable$"):
                    read(allow_network=True)
            wire.assert_called_once()
            conn.request.assert_called_once()
            response.read1.assert_not_called()
            conn.close.assert_called_once()

    def test_revoke_during_connect_no_http_request(self):
        active = True
        conn, _ = self.setup_wire()
        def connect():
            nonlocal active
            active = False
        conn.connect.side_effect = connect
        with patch("desktop.assistant.weather_readback.http.client.HTTPSConnection", return_value=conn):
            with self.assertRaisesRegex(WeatherUnavailable, "^stale_or_unapproved$"):
                read(allow_network=True, current=lambda: active)
        conn.request.assert_not_called()
        conn.close.assert_called_once()

    def test_midnight_during_connect_does_not_send_old_date(self):
        clock = NOW
        conn, _ = self.setup_wire()
        def connect():
            nonlocal clock
            clock = datetime(2026,1,2,16,0,tzinfo=timezone.utc)
        conn.connect.side_effect = connect
        with patch("desktop.assistant.weather_readback.http.client.HTTPSConnection", return_value=conn):
            with self.assertRaisesRegex(WeatherUnavailable, "^stale_or_unapproved$"):
                read(allow_network=True, now=lambda: clock)
        conn.request.assert_not_called()
        conn.close.assert_called_once()

    def test_revoke_during_read_no_second_get_or_result(self):
        active = True
        conn, response = self.setup_wire()
        def read_chunk(*_):
            nonlocal active
            active = False
            return packet().body
        response.read1.side_effect = read_chunk
        with patch("desktop.assistant.weather_readback.http.client.HTTPSConnection", return_value=conn):
            with self.assertRaisesRegex(WeatherUnavailable, "^stale_or_unapproved$"):
                read(allow_network=True, current=lambda: active)
        conn.request.assert_called_once()
        response.read1.assert_called_once()
        conn.close.assert_called_once()

    def test_oversized_truncated_or_encoded_body_is_refused(self):
        for chunks, extra in (([b"x"*16385], {"Content-Length": None}),
                              ([b"short", b""], {"Content-Length": "123"}),
                              ([], {"Content-Encoding": "gzip"}),
                              ([], {"Content-Length": "999999"})):
            conn, _ = self.setup_wire(chunks=chunks, extra=extra)
            with patch("desktop.assistant.weather_readback.http.client.HTTPSConnection",
                       return_value=conn):
                with self.assertRaisesRegex(WeatherUnavailable, "^invalid_response$"):
                    read(allow_network=True)
            conn.request.assert_called_once()
            conn.close.assert_called_once()

    def test_transport_failure_is_closed_and_not_retried(self):
        conn, _ = self.setup_wire()
        conn.getresponse.side_effect = TimeoutError("never expose raw transport error")
        with patch("desktop.assistant.weather_readback.http.client.HTTPSConnection",
                   return_value=conn) as wire:
            with self.assertRaisesRegex(WeatherUnavailable, "^transport_failed$"):
                read(allow_network=True)
        wire.assert_called_once()
        conn.request.assert_called_once()
        conn.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
