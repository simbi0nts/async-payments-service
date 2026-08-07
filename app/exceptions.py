class PaymentNotFoundError(Exception):
    pass


class InvalidCurrencyError(Exception):
    def __init__(self, currency: str) -> None:
        self.currency = currency
        super().__init__(f"Unsupported currency: {currency}")
