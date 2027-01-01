from dataclasses import dataclass


class BudgetExceededError(RuntimeError):
    pass


@dataclass
class RequestBudget:
    limit: int = 6
    attempts: int = 0

    def __post_init__(self):
        if not 1 <= self.limit <= 6:
            raise ValueError("Request limit must be between 1 and 6")

        if not 0 <= self.attempts <= self.limit:
            raise ValueError("Invalid consumed request count")

    @property
    def remaining(self) -> int:
        return self.limit - self.attempts

    def consume(self) -> int:
        if self.remaining <= 0:
            raise BudgetExceededError("LLM request budget exhausted")

        self.attempts += 1

        return self.attempts
