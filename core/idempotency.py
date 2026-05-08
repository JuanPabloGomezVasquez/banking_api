import hashlib
import json
from datetime import timedelta

from django.db import IntegrityError
from django.utils import timezone
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response

from core.exceptions import IdempotencyConflictError, IdempotencyMismatchError


def _request_hash(data: dict) -> str:
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, default=str).encode()
    ).hexdigest()


def _render_response(response: Response) -> dict:
    content = JSONRenderer().render(response.data)
    return json.loads(content)


class IdempotencyMixin:
    IDEMPOTENCY_TTL_HOURS = 24

    def _resolve_idempotency(self, request, operation: str):
        from apps.idempotency.models import IdempotencyKey

        key = request.headers.get('Idempotency-Key')
        if not key:
            return None, None

        req_hash = _request_hash(request.data)
        now = timezone.now()

        try:
            record = IdempotencyKey.objects.get(key=key, expires_at__gt=now)
        except IdempotencyKey.DoesNotExist:
            IdempotencyKey.objects.filter(key=key, expires_at__lte=now).delete()
            try:
                record = IdempotencyKey.objects.create(
                    key=key,
                    operation=operation,
                    request_hash=req_hash,
                    expires_at=now + timedelta(hours=self.IDEMPOTENCY_TTL_HOURS),
                )
                return None, record
            except IntegrityError:
                raise IdempotencyConflictError()

        if record.response_body is None:
            raise IdempotencyConflictError()

        if record.request_hash != req_hash:
            raise IdempotencyMismatchError()

        return Response(record.response_body, status=record.response_status), None

    def _commit_idempotency(self, record, response: Response) -> None:
        if record is None:
            return
        record.response_status = response.status_code
        record.response_body = _render_response(response)
        record.save(update_fields=['response_status', 'response_body'])

    def _cancel_idempotency(self, record) -> None:
        if record is not None:
            record.delete()
