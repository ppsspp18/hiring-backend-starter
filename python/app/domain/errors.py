class DomainError(Exception):
    """A business-rule violation. The API layer maps this to a 4xx response."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class InvalidOrder(DomainError):
    pass


class InvalidFill(DomainError):
    pass


class InsufficientFunds(DomainError):
    pass


class OrderStateConflict(DomainError):
    pass
