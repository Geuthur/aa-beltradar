# Standard Library
from decimal import Decimal
from http import HTTPStatus

# Django
from django.urls import reverse
from django.utils import timezone

# Alliance Auth (External Libs)
from evesde_factory.eve_sde import ItemTypeFactory

# AA Belt Radar
from beltradar.models import EveMarketPrice
from beltradar.models.beltradar import BeltSurveyEntry
from beltradar.tests import AuthTestCase
from beltradar.tests.testdata.beltradar import BeltSessionFactory

API_URL = "beltradar:api"


class TestAddSnapshotPrices(AuthTestCase):
    """Test that a new snapshot stores the market prices at snapshot time."""

    def test_add_snapshot_should_store_prices_at_snapshot_time(self):
        # given
        ore = ItemTypeFactory(name="Gneiss IV-Grade", volume=5.0)
        compressed = ItemTypeFactory(name="Compressed Gneiss IV-Grade", volume=0.05)
        EveMarketPrice.objects.create(
            eve_type=ore, average_price=Decimal("1800.00"), updated_at=timezone.now()
        )
        EveMarketPrice.objects.create(
            eve_type=compressed,
            average_price=Decimal("1900.00"),
            updated_at=timezone.now(),
        )
        session = BeltSessionFactory(owner=self.user)
        self.client.force_login(self.user)
        # when
        response = self.client.post(
            reverse(f"{API_URL}:add_snapshot", kwargs={"public_id": session.public_id}),
            data={
                "raw_data": "Gneiss IV-Grade*\t1\xa0040\t5\xa0200 m3\t1\xa0860\xa0000,00 ISK\t501 km\n"
            },
        )
        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        entry = BeltSurveyEntry.objects.get(snapshot__session=session)
        self.assertEqual(entry.price, 1800.0)
        self.assertEqual(entry.price_compressed, 1900.0)

    def test_add_snapshot_should_store_zero_without_prices(self):
        # given
        ItemTypeFactory(name="Gneiss IV-Grade", volume=5.0)
        session = BeltSessionFactory(owner=self.user)
        self.client.force_login(self.user)
        # when
        response = self.client.post(
            reverse(f"{API_URL}:add_snapshot", kwargs={"public_id": session.public_id}),
            data={
                "raw_data": "Gneiss IV-Grade*\t1\xa0040\t5\xa0200 m3\t1\xa0860\xa0000,00 ISK\t501 km\n"
            },
        )
        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        entry = BeltSurveyEntry.objects.get(snapshot__session=session)
        self.assertEqual(entry.price, 0)
        self.assertEqual(entry.price_compressed, 0)


class TestGetSnapshotOreList(AuthTestCase):
    """Test the ore list of a snapshot."""

    def test_get_snapshot_should_show_unit_prices_and_value_left(self):
        # given
        ore = ItemTypeFactory(name="Gneiss IV-Grade", volume=5.0)
        compressed = ItemTypeFactory(name="Compressed Gneiss IV-Grade", volume=0.05)
        EveMarketPrice.objects.create(
            eve_type=ore, average_price=Decimal("1800.00"), updated_at=timezone.now()
        )
        EveMarketPrice.objects.create(
            eve_type=compressed,
            average_price=Decimal("1900.00"),
            updated_at=timezone.now(),
        )
        session = BeltSessionFactory(owner=self.user)
        self.client.force_login(self.user)
        self.client.post(
            reverse(f"{API_URL}:add_snapshot", kwargs={"public_id": session.public_id}),
            data={
                "raw_data": "Gneiss IV-Grade*\t1\xa0040\t5\xa0200 m3\t1\xa0860\xa0000,00 ISK\t501 km\n"
            },
        )
        # when
        response = self.client.get(
            reverse(f"{API_URL}:get_snapshot", kwargs={"public_id": session.public_id})
        )
        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        ore_list = response.json()["ore_list"]
        self.assertEqual(len(ore_list), 1)
        self.assertEqual(ore_list[0]["units"], 1040)
        self.assertEqual(ore_list[0]["price_isk"], 1800.0)
        self.assertEqual(ore_list[0]["price_compressed"], 1900.0)
        self.assertEqual(ore_list[0]["value_left"], 1_872_000)
        self.assertEqual(ore_list[0]["value_cmp_left"], 1_976_000)
