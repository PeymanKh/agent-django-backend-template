from rest_framework import status
from rest_framework.exceptions import ErrorDetail
from rest_framework.views import exception_handler


def _normalize_details(details):
    if isinstance(details, dict):
        return {key: _normalize_details(value) for key, value in details.items()}
    if isinstance(details, list):
        return [_normalize_details(item) for item in details]
    if isinstance(details, ErrorDetail):
        return str(details)
    return details


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return response

    request = context.get("request")
    request_id = getattr(request, "request_id", None)
    details = _normalize_details(response.data)

    if isinstance(details, dict) and "detail" in details and len(details) == 1:
        message = details["detail"]
    else:
        message = "Request validation failed."

    code = getattr(exc, "default_code", "error")
    response.data = {
        "error": {
            "code": str(code),
            "message": message,
            "details": details,
        }
    }
    if request_id:
        response.data["error"]["request_id"] = request_id

    if response.status_code == status.HTTP_204_NO_CONTENT:
        response.status_code = status.HTTP_200_OK

    return response
