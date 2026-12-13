"""Import every model so metadata.create_all sees the full schema."""

from app.models.catalog import Category, Product
from app.models.order import IdempotencyKey, Order, OrderItem, OrderStatusHistory
from app.models.price_request import PriceRequest
from app.models.quote import Quote, QuoteItem
from app.models.recurring import RecurringItem, RecurringOrder
from app.models.settings import Setting
from app.models.user import AuthToken, Session, User

__all__ = [
    "AuthToken",
    "Category",
    "IdempotencyKey",
    "Order",
    "OrderItem",
    "OrderStatusHistory",
    "PriceRequest",
    "Product",
    "Quote",
    "QuoteItem",
    "RecurringItem",
    "RecurringOrder",
    "Session",
    "Setting",
    "User",
]
