# t1d-app

Aplikacja wspierająca codzienne zarządzanie cukrzycą typu 1 (T1D): zapis pomiarów glikemii, dawek insuliny i posiłków oraz ich przegląd. Backend w Pythonie, dane w lokalnej bazie SQLite.

## Struktura

Planowana struktura: katalogi `app/`, `tests/` i `data/` oraz plik `.env.example` jeszcze nie istnieją i zostaną dodane w kolejnych commitach.

```
t1d-app/
├── app/            # kod aplikacji
├── tests/          # testy
├── data/           # lokalna baza SQLite (poza repo)
├── .env.example    # wzór zmiennych środowiskowych
├── .gitignore
└── README.md
```

## Uruchomienie

```bash
python3 -m venv .venv
source .venv/bin/activate
cp .env.example .env   # uzupełnij wartości
```

Plik `.env`, baza danych, klucze i logi nie trafiają do repozytorium (zob. `.gitignore`).
