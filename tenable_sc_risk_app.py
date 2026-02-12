#!/usr/bin/env python3
"""Tenable.sc AcceptRiskRule / RecastRiskRule CLI."""

from __future__ import annotations

import argparse
import json
import os
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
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
    DATE_KEYS = {"expires", "expirationDate", "expiration", "expiry", "expirationTime"}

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
    def unix_to_warsaw_date(unix_value: int | str) -> str:
        ts = int(unix_value)
        return datetime.fromtimestamp(ts, tz=WARSAW_TZ).strftime("%Y-%m-%d")

    @staticmethod
    def date_to_warsaw_iso_utc(date_str: str) -> str:
        """YYYY-MM-DD -> ISO 8601 UTC na koniec dnia warszawskiego."""
        dt_local = datetime.strptime(date_str, "%Y-%m-%d").replace(
            hour=23, minute=59, second=59, tzinfo=WARSAW_TZ
        )
        dt_utc = dt_local.astimezone(timezone.utc)
        return dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    @staticmethod
    def iso_to_warsaw_date(iso_value: str) -> Optional[str]:
        try:
            dt = datetime.fromisoformat(iso_value.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(WARSAW_TZ).strftime("%Y-%m-%d")
        except ValueError:
            return None

    def _normalize_dates_in_response(self, data: Any) -> Any:
        if isinstance(data, list):
            return [self._normalize_dates_in_response(item) for item in data]

        if isinstance(data, dict):
            out: Dict[str, Any] = {}
            for key, value in data.items():
                if key in self.DATE_KEYS and value is not None:
                    if isinstance(value, (int, float)) or str(value).isdigit():
                        out[f"{key}WarsawDate"] = self.unix_to_warsaw_date(value)
                    elif isinstance(value, str):
                        converted = self.iso_to_warsaw_date(value)
                        if converted:
                            out[f"{key}WarsawDate"] = converted
                out[key] = self._normalize_dates_in_response(value)
            return out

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
    ) -> Dict[str, Any]:
        url = f"{self.config.base_url}{path}"
        headers = dict(self._default_headers)

        if self._token:
            headers["X-SecurityCenter"] = self._token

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
            raise ValueError("Podaj ACCESS/SECRET key albo USERNAME/PASSWORD.")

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

    def add_accept_risk_rule(
        self,
        plugin_ids: List[int],
        repository_ids: List[int],
        comment: Optional[str] = None,
        expires_date: Optional[str] = None,
        host_ids: Optional[List[int]] = None,
        asset_ids: Optional[List[int]] = None,
        port: Optional[int] = None,
        protocol: Optional[str] = None,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "pluginID": plugin_ids[0] if len(plugin_ids) == 1 else plugin_ids,
            "repositoryIDs": repository_ids,
        }
        if comment:
            payload["comment"] = comment
        if expires_date:
            payload["expires"] = self.date_to_warsaw_iso_utc(expires_date)
        if host_ids:
            payload["hostIDs"] = host_ids
        if asset_ids:
            payload["assetIDs"] = asset_ids
        if port is not None:
            payload["port"] = port
        if protocol:
            payload["protocol"] = protocol.lower()

        return self._request("POST", "/rest/acceptRiskRule", payload=payload)

    def add_recast_risk_rule(
        self,
        plugin_ids: List[int],
        repository_ids: List[int],
        severity: int,
        comment: Optional[str] = None,
        expires_date: Optional[str] = None,
        host_ids: Optional[List[int]] = None,
        asset_ids: Optional[List[int]] = None,
        port: Optional[int] = None,
        protocol: Optional[str] = None,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "pluginID": plugin_ids[0] if len(plugin_ids) == 1 else plugin_ids,
            "repositoryIDs": repository_ids,
            "severity": severity,
        }
        if comment:
            payload["comment"] = comment
        if expires_date:
            payload["expires"] = self.date_to_warsaw_iso_utc(expires_date)
        if host_ids:
            payload["hostIDs"] = host_ids
        if asset_ids:
            payload["assetIDs"] = asset_ids
        if port is not None:
            payload["port"] = port
        if protocol:
            payload["protocol"] = protocol.lower()

        return self._request("POST", "/rest/recastRiskRule", payload=payload)

    def get_accept_risk_rules(self) -> Dict[str, Any]:
        return self._request("GET", "/rest/acceptRiskRule")

    def get_recast_risk_rules(self) -> Dict[str, Any]:
        return self._request("GET", "/rest/recastRiskRule")

    def delete_accept_risk_rule(self, rule_id: int) -> Dict[str, Any]:
        return self._request("DELETE", f"/rest/acceptRiskRule/{rule_id}")

    def delete_recast_risk_rule(self, rule_id: int) -> Dict[str, Any]:
        return self._request("DELETE", f"/rest/recastRiskRule/{rule_id}")


def parse_int_list(raw: str) -> List[int]:
    values = [item.strip() for item in raw.split(",") if item.strip()]
    if not values:
        raise argparse.ArgumentTypeError("Lista nie może być pusta")
    try:
        return [int(item) for item in values]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Wartości muszą być liczbami całkowitymi") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Tenable.sc CLI: AcceptRiskRule / RecastRiskRule + konwersje dat do Warszawy"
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
    parser.add_argument("--insecure", action="store_true")

    sub = parser.add_subparsers(dest="command", required=True)

    add_accept = sub.add_parser("add-accept", help="Dodaj AcceptRiskRule")
    add_accept.add_argument("--plugin-ids", required=True, type=parse_int_list)
    add_accept.add_argument("--repository-ids", required=True, type=parse_int_list)
    add_accept.add_argument("--comment")
    add_accept.add_argument("--expires-date", help="YYYY-MM-DD (bez czasu)")
    add_accept.add_argument("--host-ids", type=parse_int_list)
    add_accept.add_argument("--asset-ids", type=parse_int_list)
    add_accept.add_argument("--port", type=int)
    add_accept.add_argument("--protocol", choices=["tcp", "udp", "TCP", "UDP"])

    add_recast = sub.add_parser("add-recast", help="Dodaj RecastRiskRule")
    add_recast.add_argument("--plugin-ids", required=True, type=parse_int_list)
    add_recast.add_argument("--repository-ids", required=True, type=parse_int_list)
    add_recast.add_argument("--severity", type=int, choices=[0, 1, 2, 3, 4], required=True)
    add_recast.add_argument("--comment")
    add_recast.add_argument("--expires-date", help="YYYY-MM-DD (bez czasu)")
    add_recast.add_argument("--host-ids", type=parse_int_list)
    add_recast.add_argument("--asset-ids", type=parse_int_list)
    add_recast.add_argument("--port", type=int)
    add_recast.add_argument("--protocol", choices=["tcp", "udp", "TCP", "UDP"])

    sub.add_parser("get-accept", help="Pobierz AcceptRiskRule")
    sub.add_parser("get-recast", help="Pobierz RecastRiskRule")

    del_accept = sub.add_parser("delete-accept", help="Usuń AcceptRiskRule")
    del_accept.add_argument("--id", type=int, required=True)

    del_recast = sub.add_parser("delete-recast", help="Usuń RecastRiskRule")
    del_recast.add_argument("--id", type=int, required=True)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    client = TenableSCClient(
        TenableSCConfig(
            base_url=args.base_url.rstrip("/"),
            access_key=args.access_key,
            secret_key=args.secret_key,
            username=args.username,
            password=args.password,
            verify_ssl=not args.insecure,
        )
    )

    try:
        client.authenticate()

        if args.command == "add-accept":
            result = client.add_accept_risk_rule(
                plugin_ids=args.plugin_ids,
                repository_ids=args.repository_ids,
                comment=args.comment,
                expires_date=args.expires_date,
                host_ids=args.host_ids,
                asset_ids=args.asset_ids,
                port=args.port,
                protocol=args.protocol,
            )
        elif args.command == "add-recast":
            result = client.add_recast_risk_rule(
                plugin_ids=args.plugin_ids,
                repository_ids=args.repository_ids,
                severity=args.severity,
                comment=args.comment,
                expires_date=args.expires_date,
                host_ids=args.host_ids,
                asset_ids=args.asset_ids,
                port=args.port,
                protocol=args.protocol,
            )
        elif args.command == "get-accept":
            result = client.get_accept_risk_rules()
        elif args.command == "get-recast":
            result = client.get_recast_risk_rules()
        elif args.command == "delete-accept":
            result = client.delete_accept_risk_rule(args.id)
        elif args.command == "delete-recast":
            result = client.delete_recast_risk_rule(args.id)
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
