from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import HTTPException, Request, Response
from fastapi.routing import APIRoute
from starlette.formparsers import MultiPartException, MultiPartParser

from app.core.config import get_settings


class ImageTooLargeError(MultiPartException):
    """Raised when an uploaded image exceeds the configured limit."""


class ImageMultipartParser(MultiPartParser):
    def __init__(self, request: Request) -> None:
        self.max_image_bytes = get_settings().max_image_mb * 1024 * 1024
        self.spool_max_size = self.max_image_bytes
        self.max_file_size = self.max_image_bytes
        self.file_bytes = 0

        super().__init__(
            request.headers,
            request.stream(),
            max_files=1,
            max_fields=10,
        )

    def on_part_begin(self) -> None:
        super().on_part_begin()
        self.file_bytes = 0

    def on_part_data(self, data: bytes, start: int, end: int) -> None:
        if self._current_part.file is not None:
            self.file_bytes += end - start

            if self.file_bytes > self.max_image_bytes:
                raise ImageTooLargeError("Image file too large")

        super().on_part_data(data, start, end)


class ImageUploadRoute(APIRoute):
    def get_route_handler(
        self,
    ) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        original_handler = super().get_route_handler()

        async def custom_handler(request: Request) -> Response:
            content_type = request.headers.get("content-type", "")

            if content_type.lower().startswith("multipart/form-data"):
                parser = ImageMultipartParser(request)

                try:
                    form = await parser.parse()
                except ImageTooLargeError as exc:
                    raise HTTPException(
                        status_code=413,
                        detail="Image file too large",
                    ) from exc
                except MultiPartException as exc:
                    raise HTTPException(
                        status_code=400,
                        detail="Invalid multipart data",
                    ) from exc

                request._form = form

                try:
                    return await original_handler(request)
                finally:
                    await form.close()

            return await original_handler(request)

        return custom_handler
