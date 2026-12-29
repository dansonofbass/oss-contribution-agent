from pydantic import SecretStr

from oss_agent.domain import ProviderName


class MemoryCredentialStore:
    """Installation-scoped memory only; never serializes UI credentials."""

    def __init__(self) -> None:
        self._values: dict[tuple[str, ProviderName], SecretStr] = {}

    def get(self, owner: str, provider: ProviderName) -> SecretStr | None:
        return self._values.get((owner, provider))

    def set(self, owner: str, provider: ProviderName, value: SecretStr) -> None:
        self._values[owner, provider] = value

    def delete(self, owner: str, provider: ProviderName) -> None:
        self._values.pop((owner, provider), None)
