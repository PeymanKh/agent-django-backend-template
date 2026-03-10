from rest_framework import status
from rest_framework.response import Response


def success_response(data, *, meta=None, status_code=status.HTTP_200_OK):
    payload = {"data": data}
    if meta is not None:
        payload["meta"] = meta
    return Response(payload, status=status_code)
