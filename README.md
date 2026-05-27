# Async Payment Processor

Сервис принимает платежи, сохраняет их в PostgreSQL, кладет событие в `outbox`, отдельный outbox-dispatcher публикует событие в RabbitMQ `payments.new`, consumer обрабатывает платеж, обновляет статус и отправляет webhook.

## Локальный запуск без Docker

```bash
cp .env.example .env
poetry install
poetry run alembic upgrade head
poetry run uvicorn app.main:app --reload
```

Отдельными терминалами:

```bash
poetry run python -m app.outbox_worker
poetry run python -m app.worker
```

## Docker

```bash
cp .env.docker .env.docker.local  

docker compose up --build
```

RabbitMQ UI: http://localhost:15672, логин/пароль `guest/guest`.
API docs: http://localhost:8000/docs.

## Пример создания платежа

```bash
curl -X POST http://localhost:8000/api/v1/payments \
  -H "Content-Type: application/json" \
  -H "X-API-Key: local-secret-key" \
  -H "Idempotency-Key: order-10001" \
  -d '{
    "amount": "1499.90",
    "currency": "RUB",
    "description": "Order #10001",
    "metadata": {"order_id": "10001"},
    "webhook_url": "https://webhook.site/your-url"
  }'
```

## Пример получения платежа

```bash
curl http://localhost:8000/api/v1/payments/<payment_id> \
  -H "X-API-Key: local-secret-key"
```
