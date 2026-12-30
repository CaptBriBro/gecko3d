class DomainError(Exception):
    """Base application exception, independent from HTTP."""


class NotFound(DomainError):
    pass


class Conflict(DomainError):
    pass


class InvalidInput(DomainError):
    pass
