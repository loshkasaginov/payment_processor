from faststream.rabbit import RabbitBroker, RabbitQueue

from app.core.config import settings

broker = RabbitBroker(settings.rabbitmq_url)

payments_new_queue = RabbitQueue(
    name=settings.payments_new_queue,
    durable=True,
)

payments_dlq_queue = RabbitQueue(
    name=settings.payments_dlq_queue,
    durable=True,
)
