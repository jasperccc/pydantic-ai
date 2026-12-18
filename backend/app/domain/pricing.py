import logging
from decimal import Decimal

from genai_prices import calc_price

logger = logging.getLogger(__name__)


def calculate_cost(usage, model: str) -> Decimal:
    """按 genai-prices 价目表把一次 run 的 usage 折算成美元；查不到价格时记 0 并打日志。"""
    provider_id, _, model_name = model.partition(":")
    try:
        price = calc_price(
            usage, model_name or model, provider_id=provider_id or "deepseek"
        )
        return Decimal(str(price.total_price))
    except Exception:
        logger.warning("price calculation failed for model %s", model, exc_info=True)
        return Decimal(0)
