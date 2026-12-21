"""Eero API."""

import logging

_LOGGER = logging.getLogger(__name__)


class EeroException(Exception):
    """EeroException."""

    def __init__(
        self,
        code: int | None = None,
        error: str | None = None,
        message: str | None = None,
        payload: str | None = None,
        server_time: str | None = None,
    ) -> None:
        """Initialize."""
        super().__init__()
        self.code = code
        self.error = error
        self.message = message
        self.payload = payload
        self.server_time = server_time
        exception = self.__class__.__name__
        if self.code:
            exception = f"{exception}\n- Code: {self.code}"
        if self.error:
            exception = f"{exception}\n- Error: {self.error}"
        if self.message:
            exception = f"{exception}\n- Message: {self.message}"
        if self.payload:
            exception = f"{exception}\n- Payload: {self.payload}"
        if self.server_time:
            exception = f"{exception}\n- Server time: {self.server_time}"
        _LOGGER.error(exception)
