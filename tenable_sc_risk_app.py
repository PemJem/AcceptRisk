#!/usr/bin/env python3
"""CLI do operacji Recast/Accept Risk przez API Tenable.sc z konwersją dat Unix↔Warszawa."""

from __future__ import annotations

import argparse
import json
import os
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, Optional
from zoneinfo import ZoneInfo

WARSAW_TZ = ZoneInfo("Europe/Warsaw")


@dataclass
class TenableSCConfig:
    base_url: str
    access_key: Optional[str] = None
    secret_key: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    verify_ssl: bool = True


class TenableSCClient:
    """Lekki klient Tenable.sc oparty o stdlib urllib."""

    DATE_FIELDS = {"expirationDate", "expires", "expiration", "expiry", "expirationTime"}

    def __init__(self, config: TenableSCConfig) -> None:
        self.config = config
        self._token: Optional[str] = None
        self._default_headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        if config.access_key and config.secret_key:
            self._default_headers[
                "x-apikey"
            ] = f"accessKey={config.access_key}; secretKey={config.secret_key}"

    @staticmethod
    def date_to_unix_warsaw(date_str: str) -> int:
        """Konwertuje datę YYYY-MM-DD (bez czasu) na Unix timestamp 00:00:00 Europe/Warsaw."""
        dt = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=WARSAW_TZ)
        return int(dt.timestamp())

    @staticmethod
    def unix_to_warsaw_date(unix_value: int | str) -> str:
        """Konwertuje Unix timestamp na datę YYYY-MM-DD w strefie Europe/Warsaw."""
        ts = int(unix_value)
        return datetime.fromtimestamp(ts, tz=WARSAW_TZ).strftime("%Y-%m-%d")

    def _normalize_dates_in_response(self, data: Any) -> Any:
        """Rekurencyjnie zamienia daty unixowe na YYYY-MM-DD (Warszawa) w odpowiedzi API."""
        if isinstance(data, list):
            return [self._normalize_dates_in_response(item) for item in data]

        if isinstance(data, dict):
            normalized: Dict[str, Any] = {}
            for key, value in data.items():
                if (
                    key in self.DATE_FIELDS
                    and value is not None
                    and str(value).isdigit()
                ):
                    normalized[f"{key}WarsawDate"] = self.unix_to_warsaw_date(value)
                normalized[key] = self._normalize_dates_in_response(value)
            return normalized

        return data

    def _ssl_context(self) -> Optional[ssl.SSLContext]:
        if self.config.verify_ssl:
            return None

        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx

    def _request(
        self,
        method: str,
        path: str,
        payload: Optional[Dict[str, Any]] = None,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        url = f"{self.config.base_url}{path}"
        headers = dict(self._default_headers)

        if self._token:
            headers["X-SecurityCenter"] = self._token

        if extra_headers:
            headers.update(extra_headers)

        data = None
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")

        req = urllib.request.Request(url, data=data, headers=headers, method=method)

        try:
            with urllib.request.urlopen(req, context=self._ssl_context(), timeout=30) as res:
                body = res.read().decode("utf-8")
                parsed = json.loads(body) if body else {}
                return self._normalize_dates_in_response(parsed)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"Błąd HTTP ({exc.code}): {body}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Błąd połączenia: {exc.reason}") from exc

    def authenticate(self) -> None:
        if self.config.access_key and self.config.secret_key:
            return

        if not (self.config.username and self.config.password):
            raise ValueError(
                "Podaj ACCESS/SECRET key albo USERNAME/PASSWORD dla Tenable.sc."
            )

        response = self._request(
            "POST",
            "/rest/token",
            payload={"username": self.config.username, "password": self.config.password},
        )

        token = response.get("response", {}).get("token")
        if not token:
            raise RuntimeError(f"Brak tokena w odpowiedzi: {response}")

        self._token = str(token)

    def logout(self) -> None:
        if self._token:
            try:
                self._request("DELETE", "/rest/token")
            finally:
                self._token = None

    def recast_risk(
        self,
        vulnerability_id: int,
        recast_id: int,
        comment: str,
        expires_at: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Tworzy/aktualizuje regułę Recast Risk i wysyła datę wygaśnięcia jako Unix (Warszawa)."""
        payload: Dict[str, Any] = {
            "vulnerabilityId": vulnerability_id,
            "recastRisk": recast_id,
            "comments": comment,
        }
        if expires_at:
            payload["expirationDate"] = self.date_to_unix_warsaw(expires_at)

        return self._request("POST", "/rest/recastRisk", payload=payload)

    def accept_risk(
        self,
        vulnerability_id: int,
        reason: str,
        expires_at: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Tworzy/aktualizuje regułę Accept Risk i wysyła datę wygaśnięcia jako Unix (Warszawa)."""
        payload: Dict[str, Any] = {
            "vulnerabilityId": vulnerability_id,
            "reason": reason,
        }
        if expires_at:
            payload["expirationDate"] = self.date_to_unix_warsaw(expires_at)

        return self._request("POST", "/rest/acceptRisk", payload=payload)

    def get_accept_risk(self) -> Dict[str, Any]:
        """Pobiera reguły Accept Risk (GET) i zwraca z dodatkowymi polami *WarsawDate."""
        return self._request("GET", "/rest/acceptRisk")

    def get_recast_risk(self) -> Dict[str, Any]:
        """Pobiera reguły Recast Risk (GET) i zwraca z dodatkowymi polami *WarsawDate."""
        return self._request("GET", "/rest/recastRisk")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Tenable.sc CLI: recast i accept risk po API + konwersja dat Unix↔Warszawa"
    )
    parser.add_argument(
        "--base-url",
        default=os.getenv("TENABLE_SC_BASE_URL", "https://tenable-sc.local"),
        help="Adres Tenable.sc, np. https://sc.company.local",
    )
    parser.add_argument("--access-key", default=os.getenv("TENABLE_SC_ACCESS_KEY"))
    parser.add_argument("--secret-key", default=os.getenv("TENABLE_SC_SECRET_KEY"))
    parser.add_argument("--username", default=os.getenv("TENABLE_SC_USERNAME"))
    parser.add_argument("--password", default=os.getenv("TENABLE_SC_PASSWORD"))
    parser.add_argument(
        "--insecure",
        action="store_true",
        help="Wyłącza weryfikację certyfikatu SSL (tylko testowo).",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    recast = subparsers.add_parser("recast", help="Recast risk dla podatności")
    recast.add_argument("--vulnerability-id", type=int, required=True)
    recast.add_argument("--recast-id", type=int, required=True)
    recast.add_argument("--comment", required=True)
    recast.add_argument(
        "--expires-at",
        help="Data wygaśnięcia (YYYY-MM-DD), konwertowana do Unix timestamp (Europe/Warsaw).",
    )

    accept = subparsers.add_parser("accept", help="Accept risk dla podatności")
    accept.add_argument("--vulnerability-id", type=int, required=True)
    accept.add_argument("--reason", required=True)
    accept.add_argument(
        "--expires-at",
        help="Data wygaśnięcia (YYYY-MM-DD), konwertowana do Unix timestamp (Europe/Warsaw).",
    )

    subparsers.add_parser("get-accept", help="Pobierz reguły Accept Risk (GET)")
    subparsers.add_parser("get-recast", help="Pobierz reguły Recast Risk (GET)")

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    config = TenableSCConfig(
        base_url=args.base_url.rstrip("/"),
        access_key=args.access_key,
        secret_key=args.secret_key,
        username=args.username,
        password=args.password,
        verify_ssl=not args.insecure,
    )

    client = TenableSCClient(config)

    try:
        client.authenticate()

        if args.command == "recast":
            result = client.recast_risk(
                vulnerability_id=args.vulnerability_id,
                recast_id=args.recast_id,
                comment=args.comment,
                expires_at=args.expires_at,
            )
        elif args.command == "accept":
            result = client.accept_risk(
                vulnerability_id=args.vulnerability_id,
                reason=args.reason,
                expires_at=args.expires_at,
            )
        elif args.command == "get-accept":
            result = client.get_accept_risk()
        elif args.command == "get-recast":
            result = client.get_recast_risk()
        else:
            parser.error("Nieznana komenda")
            return 2

        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"Błąd: {exc}")
        return 1
    finally:
        client.logout()


if __name__ == "__main__":
    raise SystemExit(main())
