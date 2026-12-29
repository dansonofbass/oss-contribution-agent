class AdapterError(Exception):
    """Safe public error code; never includes upstream body, URL or credentials."""

    def __init__(self, code: str, retry_after: str | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.retry_after = retry_after
