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

Każdy endpoint poza `/health` wymaga nagłówka `X-API-Key`.

**Strefa czasu.** Wszystkie czasy są w strefie `Europe/Warsaw` (CET +01:00 zimą, CEST +02:00 latem):

- `taken_at` z podaną strefą (np. `2026-07-01T10:00:00Z`) – użyta jest ta strefa,
- `taken_at` bez strefy (np. `2026-07-01T12:00:00`) – traktowany jako czas warszawski,
- czas pominięty przez zmianę na letnią (np. `2026-03-29T02:30:00`) – 422, nie jest przesuwany,
- w zmianę na zimową czas z dwóch wystąpień (np. `2026-10-25T02:30:00`) jest traktowany jako wcześniejszy (czas letni).

**Zapis.** Baza przechowuje wyłącznie UTC w formacie ISO 8601 z `+00:00`, np. `2026-07-01T10:00:00+00:00`. Dzięki temu porównania tekstowe są poprawne także przy zmianie czasu.

**Odpowiedź.** `taken_at` jest zwracany w czasie warszawskim z przesunięciem, np. `2026-07-01T12:00:00+02:00`.

| Endpoint | Pola `POST` |
|---|---|
| `/glucose` | `taken_at`, `mg_dl` (10-1000) |
| `/insulin` | `taken_at`, `units` (j., do 100), `kind` (`bolus`/`basal`), `name` (opcjonalnie, 1-100 znaków po przycięciu spacji; same spacje dają 422) |
| `/meals` | `taken_at`, `description`, `carbs_g` (0-500) |

Błędne dane dają 422 i nic nie zapisują. Liczby muszą być liczbami JSON (nie tekstem ani `true`/`false`), `mg_dl` całkowitą. `taken_at` nie może wyprzedzać czasu serwera o więcej niż 5 minut. Nieznane pola są odrzucane. Odpowiedź 422 nie powtarza przesłanych wartości.

`GET` zwraca najnowsze wpisy (`?limit=`, domyślnie 100, maks. 1000). Edycji i usuwania jeszcze nie ma.

Filtr zakresu dat (wszystkie trzy listy, `/glucose`, `/insulin`, `/meals`):

- `from` – od (włącznie), `to` – do (włącznie), porównywane po `taken_at` jako chwile w czasie,
- czas z podaną strefą jest używany jak podany; czas bez strefy jest czasem warszawskim (jak przy zapisie),
- sama data (`YYYY-MM-DD`) oznacza cały dzień warszawski: `from` od 00:00, `to` do 23:59:59.999999 (np. wpis o 23:30 czasu polskiego w dniu `to` jest w wynikach),
- błędna data lub czas pominięty przez zmianę czasu – 422,
- `from` nie może być późniejsze niż `to` – 422,
- `limit` działa już po filtrze: zwraca najnowsze pasujące wpisy.

Przykłady: `GET /glucose?from=2026-01-01&to=2026-01-02&limit=50` (dwa pełne dni warszawskie), `GET /glucose?from=2026-01-01T00:00:00Z&to=2026-01-02T00:00:00Z`.

Dane w testach są syntetyczne; prawdziwych danych zdrowotnych nie wolno dodawać do repozytorium.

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
