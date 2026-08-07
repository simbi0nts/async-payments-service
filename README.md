# Payment Service

Асинхронный микросервис обработки платежей на FastAPI + RabbitMQ + PostgreSQL.

## Архитектура

```
POST /payments
      │
      V
  API Service ──> payments + outbox (одна транзакция)
      │
      │  Outbox Publisher (background task, polling каждую 1с)
      V
  RabbitMQ [payments.new]
      │
      V
  Consumer ──> gateway emulation (2-5s, 90/10%)
           ──> update DB status
           ──> webhook (3 попытки, экспоненциальный backoff)
           
  При ошибке: retry x3 -> [payments.dlq]
```

**Ключевые решения:**
- **Outbox pattern** - событие пишется в `outbox` в той же транзакции что и `payments`, гарантируя отсутствие потери сообщений при сбое между записью и публикацией.
- **Idempotency key** - повторный запрос с тем же ключом возвращает данные существующего платежа без создания дубликата.
- **Идемпотентный consumer** - если сообщение обработано повторно (payment.status != pending), оно пропускается.
- **DLQ** - очередь `payments.new` настроена с `x-dead-letter-exchange`; после 3 неудачных попыток FastStream nack'ает сообщение и RabbitMQ маршрутизирует его в `payments.dlq`.

## Запуск

```bash
cp .env.example .env
docker compose up --build
```

Сервис будет доступен на `http://localhost:8000`.  
RabbitMQ Management UI: `http://localhost:15672` (guest/guest).

## API

Все запросы требуют заголовок `X-API-Key: secret-api-key`.

### Создать платёж

```bash
curl -X POST http://localhost:8000/api/v1/payments \
  -H "Content-Type: application/json" \
  -H "X-API-Key: secret-api-key" \
  -H "Idempotency-Key: unique-key-123" \
  -d '{
    "amount": "100.00",
    "currency": "RUB",
    "description": "Test payment",
    "metadata": {"order_id": "42"},
    "webhook_url": "https://webhook.site/your-unique-id"
  }'
```

**Ответ (202 Accepted):**
```json
{
  "payment_id": "a1b2c3d4-...",
  "status": "pending",
  "created_at": "2026-04-20T10:00:00"
}
```

### Получить платёж

```bash
curl http://localhost:8000/api/v1/payments/a1b2c3d4-... \
  -H "X-API-Key: secret-api-key"
```

**Ответ:**
```json
{
  "id": "a1b2c3d4-...",
  "amount": "100.0000",
  "currency": "RUB",
  "description": "Test payment",
  "metadata": {"order_id": "42"},
  "status": "succeeded",
  "idempotency_key": "unique-key-123",
  "webhook_url": "https://webhook.site/...",
  "created_at": "2026-04-20T10:00:00",
  "processed_at": "2026-04-20T10:00:03"
}
```

### Swagger UI

`http://localhost:8000/docs`

## Стек

| Компонент | Технология |
|-----------|-----------|
| API | FastAPI 0.136, Pydantic v2 |
| ORM | SQLAlchemy 2.0 async |
| БД | PostgreSQL 16 |
| Брокер | RabbitMQ 3.13 |
| Consumer | FastStream 0.6 |
| Миграции | Alembic |
| Упаковка | Docker Compose |
| Зависимости | Poetry |
