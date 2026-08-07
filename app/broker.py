from faststream.rabbit import RabbitBroker, RabbitExchange, RabbitQueue
from faststream.rabbit.schemas import ExchangeType

from app.config import settings

broker = RabbitBroker(settings.RABBITMQ_URL)

# Dead-letter exchange and queue
dlx = RabbitExchange("payments.dead", type=ExchangeType.DIRECT, durable=True)
dlq = RabbitQueue("payments.dlq", durable=True, routing_key="payments.dlq")

# Main payments queue - failed messages are routed to DLX
payments_queue = RabbitQueue(
    "payments.new",
    durable=True,
    arguments={
        "x-dead-letter-exchange": "payments.dead",
        "x-dead-letter-routing-key": "payments.dlq",
    },
)
