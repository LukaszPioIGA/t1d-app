# t1d-app

Aplikacja wspierająca codzienne zarządzanie cukrzycą typu 1 (T1D): zapis pomiarów glikemii, dawek insuliny i posiłków oraz ich przegląd. Backend w Pythonie, dane w lokalnej bazie SQLite.

## Struktura

```
t1d-app/
├── .github/workflows/ci.yml  # testy przy push i pull request
├── app/                      # kod aplikacji
├── tests/                    # testy (tylko dane syntetyczne)
├── data/                     # lokalna baza SQLite (zawartość poza repo)
├── .env.example              # wzór zmiennych środowiskowych
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml, uv.lock   # zależności (uv)
└── README.md
```

## API

Każdy endpoint poza `/health` wymaga nagłówka `X-API-Key`. Czas (`taken_at`) w ISO 8601 ze strefą, zapisywany w UTC.

| Endpoint | Pola `POST` |
|---|---|
| `/glucose` | `taken_at`, `mg_dl` (10-1000) |
| `/insulin` | `taken_at`, `units` (j., do 100), `kind` (`bolus`/`basal`), `name` (opcjonalnie) |
| `/meals` | `taken_at`, `description`, `carbs_g` (0-500) |

Błędne dane dają 422 i nic nie zapisują. Liczby muszą być liczbami JSON (nie tekstem ani `true`/`false`), `mg_dl` całkowitą. `taken_at` nie może wyprzedzać czasu serwera o więcej niż 5 minut. Nieznane pola są odrzucane. Odpowiedź 422 nie powtarza przesłanych wartości.

`GET` zwraca najnowsze wpisy (`?limit=`, domyślnie 100, maks. 1000). Edycji i usuwania jeszcze nie ma.

## Uruchomienie

```bash
cp .env.example .env   # wpisz API_KEY
chmod 600 .env
```

Lokalnie (wymaga [uv](https://docs.astral.sh/uv/)):

```bash
uv run --env-file .env uvicorn app.main:app
uv run pytest
```

Na VM 104 (Docker):

```bash
docker compose up -d --build
curl http://localhost:8000/health
```

Jeśli `id -u` zwraca inny numer niż 1000, ustaw `APP_UID` i `APP_GID` przed `docker compose up`.

API działa po zwykłym HTTP na porcie 8000: tylko do sieci domowej, nie wystawiaj go do internetu.

Plik `.env`, baza danych, klucze i logi nie trafiają do repozytorium (zob. `.gitignore`).
