"""Internal mapping from public request models to API payloads."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from enum import Enum
from typing import Any

from .models import (
    BaseCreateImageRequest,
    BatchCreateImageRequest,
    CreateHtmlCssImageRequest,
    CreateImageRequest,
    CreateTemplatedImageRequest,
    CreateUrlImageRequest,
    PDFOptions,
    PDFValueInput,
    PDFValueWithUnits,
    RequestOverride,
    TemplatedBatchImageOptions,
)
from .recordings import (
    CreateHtmlCssRecordingRequest,
    CreateRecordingRequest,
    CreateUrlRecordingRequest,
)


class RequestMapper:
    """Serialize typed request models for HCTI API operations."""

    @classmethod
    def map_recording(cls, request: CreateRecordingRequest) -> dict[str, Any]:
        """Serialize a recording without adding defaults or validating API options."""
        if not isinstance(
            request, (CreateHtmlCssRecordingRequest, CreateUrlRecordingRequest)
        ):
            raise TypeError(f"Unsupported request type: {type(request).__name__}")
        payload: dict[str, Any] = cls._recording_value(request)
        if isinstance(request, CreateHtmlCssRecordingRequest):
            payload.pop("google_fonts", None)
            fonts = cls._map_google_fonts(request.google_fonts)
            if fonts is not None:
                payload["google_fonts"] = fonts
        return payload

    @classmethod
    def map_recording_batch_item(
        cls, request: CreateRecordingRequest
    ) -> dict[str, Any]:
        payload = cls.map_recording(request)
        payload.pop("dedupe_duration_s", None)
        source = "html" if isinstance(request, CreateHtmlCssRecordingRequest) else "url"
        if not payload.get(source):
            payload.pop(source, None)
        return payload

    @classmethod
    def _recording_value(cls, value: Any) -> Any:
        if isinstance(value, Enum):
            return value.value
        if is_dataclass(value) and not isinstance(value, type):
            return {
                item.name: cls._recording_value(getattr(value, item.name))
                for item in fields(value)
                if getattr(value, item.name) is not None
            }
        if isinstance(value, Mapping):
            return {key: cls._recording_value(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [cls._recording_value(item) for item in value]
        return value

    @staticmethod
    def _map_google_fonts(font_names: list[str] | tuple[str, ...] | None) -> str | None:
        fonts: list[str] = []
        for font in font_names or ():
            processed = font.strip().replace(" ", "+")
            if processed and processed not in fonts:
                fonts.append(processed)
        return "|".join(fonts) if fonts else None

    @classmethod
    def map_request(
        cls,
        request: CreateImageRequest,
        *,
        in_batch: bool,
    ) -> dict[str, Any]:
        if isinstance(request, CreateHtmlCssImageRequest):
            return cls._map_html_request(request, in_batch=in_batch)
        if isinstance(request, CreateUrlImageRequest):
            return cls._map_url_request(request, in_batch=in_batch)
        if isinstance(request, CreateTemplatedImageRequest):
            if in_batch:
                raise TypeError("Template requests cannot be used in a batch")
            return cls.without_none(
                {
                    "template_id": request.template_id,
                    "template_version": request.template_version,
                    "template_values": dict(request.template_values),
                    "format": request.format,
                }
            )
        raise TypeError(f"Unsupported request type: {type(request).__name__}")

    @classmethod
    def map_batch_request(
        cls,
        request: BatchCreateImageRequest,
    ) -> dict[str, Any]:
        if not isinstance(
            request,
            (CreateHtmlCssImageRequest, CreateUrlImageRequest),
        ):
            raise TypeError("Batch requests must contain HTML/CSS or URL requests")
        return cls.map_request(request, in_batch=True)

    @classmethod
    def map_templated_batch_options(
        cls,
        request: TemplatedBatchImageOptions,
    ) -> dict[str, Any]:
        if not isinstance(request, TemplatedBatchImageOptions):
            raise TypeError("Template batches require TemplatedBatchImageOptions")
        return cls.without_none(
            {
                "template_id": request.template_id,
                "template_version": request.template_version,
                "template_values": (
                    dict(request.template_values)
                    if request.template_values is not None
                    else None
                ),
                "format": request.format,
            }
        )

    @classmethod
    def common_payload(
        cls,
        request: BaseCreateImageRequest,
        *,
        include_dedupe: bool = True,
    ) -> dict[str, Any]:
        """Map fields shared by POST and signed-URL operations."""

        return cls.without_none(
            {
                "format": request.format,
                "selector": request.selector,
                "device_scale": request.device_scale,
                "viewport_height": request.viewport_height,
                "viewport_width": request.viewport_width,
                "max_wait_ms": request.max_wait_ms,
                "ms_delay": request.ms_delay,
                "render_when_ready": request.render_when_ready,
                "max_render_once": request.max_render_once,
                "disable_twemoji": request.disable_twemoji,
                "color_scheme": request.color_scheme,
                "timezone": request.timezone,
                "viewport_mobile": request.viewport_mobile,
                "viewport_touch": request.viewport_touch,
                "viewport_landscape": request.viewport_landscape,
                "media_type": request.media_type,
                "proxy_id": request.proxy_id,
                "jumbo_max_width": request.jumbo_max_width,
                "jumbo_max_height": request.jumbo_max_height,
                "dedupe_duration_s": (
                    request.dedupe_duration_s if include_dedupe else None
                ),
                "storage_destination_id": request.storage_destination_id,
                "transparent_background": request.transparent_background,
                "pdf_options": cls._map_pdf_options(request.pdf_options),
            }
        )

    @staticmethod
    def without_none(values: Mapping[str, Any]) -> dict[str, Any]:
        """Remove fields whose values are ``None`` while preserving ``False``."""

        return {key: value for key, value in values.items() if value is not None}

    @classmethod
    def _map_html_request(
        cls,
        request: CreateHtmlCssImageRequest,
        *,
        in_batch: bool,
    ) -> dict[str, Any]:
        payload = cls.common_payload(request, include_dedupe=not in_batch)
        if request.request_overrides is not None:
            payload["request_overrides"] = cls._map_request_overrides(
                request.request_overrides
            )
        payload["html"] = request.html or None if in_batch else request.html
        payload["css"] = request.css

        fonts = cls._map_google_fonts(request.google_fonts)
        if fonts is not None:
            payload["google_fonts"] = fonts

        return cls.without_none(payload)

    @classmethod
    def _map_url_request(
        cls,
        request: CreateUrlImageRequest,
        *,
        in_batch: bool,
    ) -> dict[str, Any]:
        payload = cls.common_payload(request, include_dedupe=not in_batch)
        if request.request_overrides is not None:
            payload["request_overrides"] = cls._map_request_overrides(
                request.request_overrides
            )
        payload.update(
            {
                "url": request.url or None if in_batch else request.url,
                "css": request.css,
                "headers": (
                    dict(request.headers) if request.headers is not None else None
                ),
                "additional_header_origins": (
                    list(request.additional_header_origins)
                    if request.additional_header_origins is not None
                    else None
                ),
                "include_headers_on_subrequests": (
                    request.include_headers_on_subrequests
                ),
                "identify_as_hcti": request.identify_as_hcti,
                "full_screen": request.full_screen,
                "block_consent_banners": request.block_consent_banners,
            }
        )
        return cls.without_none(payload)

    @staticmethod
    def _map_request_overrides(rules: list[RequestOverride]) -> list[dict[str, Any]]:
        return [
            RequestMapper.without_none(
                {
                    "action": rule.action.value,
                    "url": rule.url,
                    "resource_types": (
                        [resource_type.value for resource_type in rule.resource_types]
                        if rule.resource_types is not None
                        else None
                    ),
                }
            )
            for rule in rules
        ]

    @classmethod
    def _map_pdf_options(
        cls,
        options: PDFOptions | None,
    ) -> dict[str, Any] | None:
        if options is None:
            return None

        payload: dict[str, Any] = {
            "print_background": options.print_background,
            "scale": options.scale,
            "page_height": (
                cls._pdf_value_to_string(options.page_height)
                if options.page_height is not None
                else None
            ),
            "page_width": (
                cls._pdf_value_to_string(options.page_width)
                if options.page_width is not None
                else None
            ),
        }
        if options.margins is not None:
            payload["margins"] = [
                cls._pdf_value_to_string(options.margins.top),
                cls._pdf_value_to_string(options.margins.right),
                cls._pdf_value_to_string(options.margins.bottom),
                cls._pdf_value_to_string(options.margins.left),
            ]
        return cls.without_none(payload)

    @classmethod
    def _pdf_value_to_string(cls, value: PDFValueInput) -> str:
        if isinstance(value, PDFValueWithUnits):
            return f"{cls._number_to_string(value.value)}{value.unit}"
        return f"{cls._number_to_string(value)}px"

    @staticmethod
    def _number_to_string(value: int | float) -> str:
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value)
