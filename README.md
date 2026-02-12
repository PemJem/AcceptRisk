# Tenable SC Risk Rules Manager

Projekt zawiera:
- frontend layout (HTML/CSS/JS) odwzorowujący widoki aplikacji,
- CLI `tenable_sc_risk_app.py` do operacji AcceptRisk/RecastRisk po API Tenable.sc.

## Layout UI

Uruchom statyczny podgląd:

```bash
python3 -m http.server 8000
```

Następnie otwórz `http://localhost:8000`.

## CLI API + konwersja dat Unix ↔ Warszawa

Skrypt: `tenable_sc_risk_app.py`

### Najważniejsze założenie dat

Dla `AcceptRisk` i `RecastRisk` system:
1. **przy wysyłce** (`accept`, `recast`) przyjmuje datę w formacie `YYYY-MM-DD` (bez czasu),
2. konwertuje ją do **Unix timestamp** dla godziny `00:00:00` w strefie `Europe/Warsaw`,
3. **przy odczycie** (`get-accept`, `get-recast`) konwertuje unixowe pola dat (`expirationDate`, `expires`, itd.) do dodatkowych pól `*WarsawDate` z datą `YYYY-MM-DD`.

### Przykłady

Accept Risk z datą:

```bash
python3 tenable_sc_risk_app.py accept \
  --base-url https://sc.company.local \
  --access-key ... \
  --secret-key ... \
  --vulnerability-id 12345 \
  --reason "Akceptacja ryzyka" \
  --expires-at 2026-12-31
```

Recast Risk z datą:

```bash
python3 tenable_sc_risk_app.py recast \
  --base-url https://sc.company.local \
  --access-key ... \
  --secret-key ... \
  --vulnerability-id 12345 \
  --recast-id 3 \
  --comment "Zmiana klasyfikacji" \
  --expires-at 2026-12-31
```

Pobranie reguł z konwersją dat do Warszawy:

```bash
python3 tenable_sc_risk_app.py get-accept --base-url https://sc.company.local --access-key ... --secret-key ...
python3 tenable_sc_risk_app.py get-recast --base-url https://sc.company.local --access-key ... --secret-key ...
```

## Uwaga

Endpointy i payloady Tenable.sc mogą się różnić zależnie od wersji. W razie potrzeby dostosuj metody w `TenableSCClient`.
