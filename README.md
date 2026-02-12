# Tenable SC Risk Rules Manager

Projekt zawiera:
- **UI layout** (`index.html`, `styles.css`, `app.js`) do zarządzania regułami,
- **CLI** (`tenable_sc_risk_app.py`) do pracy z API Tenable.sc.

## Gdzie wpisać Access Key i Secret Key?

### W UI (przeglądarka)
W zakładce **Konfiguracja** są pola:
- `Base URL`
- `Access Key`
- `Secret Key`

Po wpisaniu kliknij **Zapisz konfigurację** – dane są zapisane lokalnie w `localStorage` przeglądarki.

### W CLI
Podaj klucze przez argumenty:

```bash
--access-key YOUR_ACCESS_KEY --secret-key YOUR_SECRET_KEY
```

albo przez zmienne środowiskowe:

- `TENABLE_SC_ACCESS_KEY`
- `TENABLE_SC_SECRET_KEY`
- `TENABLE_SC_BASE_URL`

## Endpointy obsługiwane w CLI

- `POST /rest/acceptRiskRule`
- `POST /rest/recastRiskRule`
- `GET /rest/acceptRiskRule`
- `GET /rest/recastRiskRule`
- `DELETE /rest/acceptRiskRule/{id}`
- `DELETE /rest/recastRiskRule/{id}`

## Daty (wymaganie: tylko data bez czasu + konwersja Warszawa)

CLI przyjmuje `--expires-date` jako `YYYY-MM-DD` (bez czasu), a następnie:
- przy `POST` konwertuje datę do ISO 8601 UTC (`expires`) na podstawie końca dnia w strefie `Europe/Warsaw`,
- przy `GET` i innych odpowiedziach dodaje pole pomocnicze `expiresWarsawDate` (oraz podobne dla innych pól dat),
  konwertując zarówno Unix timestamp, jak i ISO na datę warszawską `YYYY-MM-DD`.

## Przykłady CLI

### 1) Dodanie AcceptRiskRule

```bash
python3 tenable_sc_risk_app.py add-accept \
  --base-url https://sc.company.local \
  --access-key YOUR_ACCESS_KEY \
  --secret-key YOUR_SECRET_KEY \
  --plugin-ids 19506 \
  --repository-ids 1,3 \
  --comment "Akceptacja ryzyka do czasu modernizacji" \
  --expires-date 2026-12-31
```

### 2) Dodanie RecastRiskRule

```bash
python3 tenable_sc_risk_app.py add-recast \
  --base-url https://sc.company.local \
  --access-key YOUR_ACCESS_KEY \
  --secret-key YOUR_SECRET_KEY \
  --plugin-ids 33812 \
  --repository-ids 1 \
  --severity 1 \
  --comment "False positive" \
  --expires-date 2026-06-30
```

### 3) Pobranie reguł

```bash
python3 tenable_sc_risk_app.py get-accept --base-url https://sc.company.local --access-key YOUR_ACCESS_KEY --secret-key YOUR_SECRET_KEY
python3 tenable_sc_risk_app.py get-recast --base-url https://sc.company.local --access-key YOUR_ACCESS_KEY --secret-key YOUR_SECRET_KEY
```

### 4) Usunięcie reguł

```bash
python3 tenable_sc_risk_app.py delete-accept --base-url https://sc.company.local --access-key YOUR_ACCESS_KEY --secret-key YOUR_SECRET_KEY --id 123
python3 tenable_sc_risk_app.py delete-recast --base-url https://sc.company.local --access-key YOUR_ACCESS_KEY --secret-key YOUR_SECRET_KEY --id 456
```

## Uruchomienie UI

```bash
python3 -m http.server 8000
```

Otwórz `http://localhost:8000`.
