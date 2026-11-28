from collections.abc import Mapping

from fastapi import Request
from fastapi.responses import JSONResponse


class ApiError(Exception):
    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        *,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
        self.message = message
        self.headers = headers

    def response(self, request: Request) -> JSONResponse:
        return JSONResponse(
            {
                "error": {
                    "code": self.code,
                    "message": self.message,
                    "request_id": request.state.request_id,
                    "details": {},
                }
            },
            status_code=self.status,
            headers=self.headers,
        )
