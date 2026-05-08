import uuid

import pytest
from django.utils import timezone

from apps.customers.models import Customer


def _make_customer(**kwargs):
    defaults = dict(
        first_name="Test",
        last_name="User",
        age=25,
        phone="111",
        document_id="DOC-CORE-001",
        email="core_test@example.com",
    )
    defaults.update(kwargs)
    return Customer.objects.create(**defaults)


@pytest.mark.django_db
class TestBaseModelDefaults:
    def test_id_is_uuid(self):
        c = _make_customer()
        assert isinstance(c.id, uuid.UUID)

    def test_is_active_default_true(self):
        c = _make_customer()
        assert c.is_active is True

    def test_deleted_at_default_none(self):
        c = _make_customer()
        assert c.deleted_at is None

    def test_created_at_set_on_creation(self):
        before = timezone.now()
        c = _make_customer()
        assert c.created_at >= before

    def test_updated_at_set_on_creation(self):
        before = timezone.now()
        c = _make_customer()
        assert c.updated_at >= before


@pytest.mark.django_db
class TestSoftDelete:
    def test_sets_is_active_false(self):
        c = _make_customer()
        c.soft_delete()
        assert c.is_active is False

    def test_sets_deleted_at_timestamp(self):
        c = _make_customer()
        before = timezone.now()
        c.soft_delete()
        assert c.deleted_at is not None
        assert c.deleted_at >= before

    def test_persists_to_database(self):
        c = _make_customer()
        c.soft_delete()
        refreshed = Customer.objects.get(pk=c.pk)
        assert refreshed.is_active is False
        assert refreshed.deleted_at is not None

    def test_soft_deleted_record_still_exists_in_db(self):
        c = _make_customer()
        c.soft_delete()
        assert Customer.objects.filter(pk=c.pk).exists()

    def test_soft_delete_does_not_delete_row(self):
        c = _make_customer()
        pk = c.pk
        c.soft_delete()
        assert Customer.objects.filter(pk=pk).count() == 1
