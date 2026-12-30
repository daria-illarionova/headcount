[![CI](https://github.com/daria-illarionova/headcount/actions/workflows/ci.yml/badge.svg)](https://github.com/daria-illarionova/headcount/actions/workflows/ci.yml)

# Headcount

A booking API for sports and fitness clubs: sessions, capacity, partner bookings and per-club roles. Django REST framework and PostgreSQL.

## Running locally

Requires Docker. Copy the example settings, then start everything:

```bash
cp .env.example .env    # then set DJANGO_SECRET_KEY and JWT_SIGNING_KEY
docker compose up -d --build
curl localhost:8000/healthz
```

This starts PostgreSQL, Redis, runs migrations, and serves the API on port 8000.

## Documentation

- API specification: [`docs/api/openapi.yaml`](docs/api/openapi.yaml)
- Architecture decisions: [`docs/adr/`](docs/adr/)
- Postmortems: [`docs/postmortems/`](docs/postmortems/)