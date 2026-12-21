# Standard Library
from decimal import Decimal
from unittest.mock import patch

# Third Party
import pook

# Django
from django.utils import timezone

# Alliance Auth
from allianceauth.eveonline.models import EveCharacter

# Alliance Auth (External Libs)
from evesde_factory.allianceauth import EveCharacterFactory, UserFactory
from evesde_factory.eve_sde import ItemTypeFactory
from evesde_factory.utils import add_character_to_user

# AA Belt Radar
from beltradar.models import (
    BeltSurveyEntry,
    BeltSurveySession,
    BeltTimer,
    EveMarketPrice,
)
from beltradar.tests import AuthTestCase
from beltradar.tests.testdata.beltradar import (
    BeltSessionFactory,
    BeltSnapshotFactory,
    BeltSurveyEntryFactory,
    BeltTimerFactory,
    UserMainFactory,
)


class TestAccessQuerySetAdminAccess(AuthTestCase):
    """Test that admin scope of visible_to and manage_to depends on beltradar.admin_access."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = UserMainFactory(
            permissions=["beltradar.basic_access", "beltradar.admin_access"]
        )
        cls.own_session = BeltSessionFactory(owner=cls.user)
        cls.foreign_private_session = BeltSessionFactory(is_public=False)
        cls.foreign_public_session = BeltSessionFactory(is_public=True)

    def test_visible_to_should_return_all_sessions_for_admin(self):
        # when
        result = BeltSurveySession.objects.visible_to(self.admin)
        # then
        self.assertSetEqual(
            set(result),
            {
                self.own_session,
                self.foreign_private_session,
                self.foreign_public_session,
            },
        )

    def test_visible_to_should_not_return_foreign_private_sessions_for_basic_user(
        self,
    ):
        # when
        result = BeltSurveySession.objects.visible_to(self.user)
        # then
        self.assertSetEqual(
            set(result), {self.own_session, self.foreign_public_session}
        )

    def test_manage_to_should_return_all_sessions_for_admin(self):
        # when
        result = BeltSurveySession.objects.manage_to(self.admin)
        # then
        self.assertSetEqual(
            set(result),
            {
                self.own_session,
                self.foreign_private_session,
                self.foreign_public_session,
            },
        )

    def test_manage_to_should_return_only_own_sessions_for_basic_user(self):
        # when
        result = BeltSurveySession.objects.manage_to(self.user)
        # then
        self.assertSetEqual(set(result), {self.own_session})


class TestAccessRules(AuthTestCase):
    """Test visible_to and manage_to of sessions and timers for every kind of user."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = UserMainFactory(
            permissions=["beltradar.basic_access", "beltradar.admin_access"]
        )
        cls.manager = UserMainFactory(
            permissions=["beltradar.basic_access", "beltradar.manage_access"]
        )
        cls.no_main = UserFactory(permissions=["beltradar.basic_access"])
        cls.objs = {}
        for model, obj_factory in (
            (BeltSurveySession, BeltSessionFactory),
            (BeltTimer, BeltTimerFactory),
        ):
            cls.objs[model] = {
                "own": obj_factory(owner=cls.user),
                "own_public": obj_factory(owner=cls.user, is_public=True),
                "foreign_private": obj_factory(is_public=False),
                "foreign_public": obj_factory(is_public=True),
                "no_main_own": obj_factory(owner=cls.no_main),
            }

    def _assert_objs(self, model, result, keys):
        self.assertSetEqual(set(result), {self.objs[model][key] for key in keys})
        # no duplicates
        self.assertEqual(result.count(), len(keys))

    def test_setup_should_have_user_without_main_character(self):
        self.assertIsNone(self.no_main.profile.main_character)

    def test_visible_to_should_return_everything_for_admin_and_superuser(self):
        for model in self.objs:
            for user in (self.admin, self.superuser):
                with self.subTest(model=model, user=user):
                    self._assert_objs(
                        model, model.objects.visible_to(user), self.objs[model]
                    )

    def test_manage_to_should_return_everything_for_admin_and_superuser(self):
        for model in self.objs:
            for user in (self.admin, self.superuser):
                with self.subTest(model=model, user=user):
                    self._assert_objs(
                        model, model.objects.manage_to(user), self.objs[model]
                    )

    def test_visible_to_should_return_own_and_public_for_owner(self):
        for model in self.objs:
            with self.subTest(model=model):
                self._assert_objs(
                    model,
                    model.objects.visible_to(self.user),
                    ["own", "own_public", "foreign_public"],
                )

    def test_manage_to_should_return_only_own_for_owner(self):
        for model in self.objs:
            with self.subTest(model=model):
                self._assert_objs(
                    model, model.objects.manage_to(self.user), ["own", "own_public"]
                )

    def test_visible_to_should_return_only_public_for_foreign_user(self):
        """manage_access alone gives no wider scope."""
        for model in self.objs:
            with self.subTest(model=model):
                self._assert_objs(
                    model,
                    model.objects.visible_to(self.manager),
                    ["own_public", "foreign_public"],
                )

    def test_manage_to_should_return_nothing_for_foreign_user(self):
        for model in self.objs:
            with self.subTest(model=model):
                self._assert_objs(model, model.objects.manage_to(self.manager), [])

    def test_should_return_nothing_without_main_character(self):
        """Neither own nor public objects without a main character."""
        for model in self.objs:
            for method in ("visible_to", "manage_to"):
                with self.subTest(model=model, method=method):
                    result = getattr(model.objects, method)(self.no_main)
                    self._assert_objs(model, result, [])

    def test_should_return_everything_for_admin_without_main_character(self):
        """The admin rule is checked before the main character."""
        admin_no_main = UserFactory(
            permissions=["beltradar.basic_access", "beltradar.admin_access"]
        )
        superuser_no_main = UserFactory(permissions=[])
        superuser_no_main.is_superuser = True
        superuser_no_main.save()
        for model in self.objs:
            for user in (admin_no_main, superuser_no_main):
                for method in ("visible_to", "manage_to"):
                    with self.subTest(model=model, user=user, method=method):
                        result = getattr(model.objects, method)(user)
                        self._assert_objs(model, result, self.objs[model])

    def test_should_restrict_an_already_filtered_queryset(self):
        """The queryset methods keep earlier filters."""
        for model in self.objs:
            with self.subTest(model=model):
                queryset = model.objects.get_queryset().filter(is_public=False)
                self._assert_objs(model, queryset.visible_to(self.user), ["own"])
                self._assert_objs(model, queryset.manage_to(self.user), ["own"])
                self._assert_objs(
                    model,
                    queryset.visible_to(self.admin),
                    ["own", "foreign_private", "no_main_own"],
                )


class TestVisibleEveCharacters(AuthTestCase):
    """Test visible_eve_characters of sessions and timers for every kind of user."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = UserMainFactory(
            permissions=["beltradar.basic_access", "beltradar.admin_access"]
        )
        cls.alt = EveCharacterFactory()
        add_character_to_user(user=cls.user, character=cls.alt)
        cls.unowned = EveCharacterFactory()
        cls.no_main = UserFactory(permissions=["beltradar.basic_access"])
        cls.no_main_character = EveCharacterFactory()
        add_character_to_user(user=cls.no_main, character=cls.no_main_character)

    def test_setup_should_have_user_without_main_character(self):
        self.assertIsNone(self.no_main.profile.main_character)
        self.assertTrue(
            self.no_main.character_ownerships.filter(
                character=self.no_main_character
            ).exists()
        )

    def test_should_return_all_characters_for_admin_and_superuser(self):
        for manager in (BeltSurveySession.objects, BeltTimer.objects):
            for user in (self.admin, self.superuser):
                with self.subTest(manager=manager, user=user):
                    result = manager.visible_eve_characters(user)
                    self.assertSetEqual(set(result), set(EveCharacter.objects.all()))
                    self.assertIn(self.unowned, result)

    def test_should_return_only_own_characters_for_user(self):
        for manager in (BeltSurveySession.objects, BeltTimer.objects):
            with self.subTest(manager=manager):
                result = manager.visible_eve_characters(self.user)
                self.assertSetEqual(
                    set(result), {self.user.profile.main_character, self.alt}
                )
                self.assertEqual(result.count(), 2)

    def test_should_return_nothing_without_main_character(self):
        for manager in (BeltSurveySession.objects, BeltTimer.objects):
            with self.subTest(manager=manager):
                result = manager.visible_eve_characters(self.no_main)
                self.assertEqual(result.count(), 0)


class TestEveMarketPriceManagerUpdateFromEsi(AuthTestCase):
    """Test EveMarketPrice.objects.update_from_esi against the ESI endpoint."""

    ESI_URL = "https://esi.evetech.net/markets/prices"

    @pook.on
    def test_should_create_price_without_adjusted_price(self):
        # given
        eve_type = ItemTypeFactory()
        pook.get(
            self.ESI_URL,
            reply=200,
            response_json=[{"average_price": 150.5, "type_id": eve_type.id}],
        )
        # when
        result = EveMarketPrice.objects.update_from_esi()
        # then
        self.assertEqual(result, 1)
        price = EveMarketPrice.objects.get(eve_type=eve_type)
        self.assertEqual(price.average_price, Decimal("150.50"))
        self.assertIsNone(price.adjusted_price)

    @pook.on
    def test_should_update_price_without_adjusted_price(self):
        # given
        eve_type = ItemTypeFactory()
        EveMarketPrice.objects.create(
            eve_type=eve_type,
            average_price=Decimal("100.00"),
            adjusted_price=Decimal("90.00"),
            updated_at=timezone.now(),
        )
        pook.get(
            self.ESI_URL,
            reply=200,
            response_json=[{"average_price": 150.5, "type_id": eve_type.id}],
        )
        # when
        result = EveMarketPrice.objects.update_from_esi()
        # then
        self.assertEqual(result, 1)
        price = EveMarketPrice.objects.get(eve_type=eve_type)
        self.assertEqual(price.average_price, Decimal("150.50"))
        self.assertIsNone(price.adjusted_price)

    @pook.on
    def test_should_skip_unknown_type_and_store_known_types(self):
        # given
        known_type = ItemTypeFactory()
        new_type = ItemTypeFactory()
        unknown_type_id = new_type.id + 1000
        EveMarketPrice.objects.create(
            eve_type=known_type,
            average_price=Decimal("100.00"),
            adjusted_price=Decimal("90.00"),
            updated_at=timezone.now(),
        )
        pook.get(
            self.ESI_URL,
            reply=200,
            response_json=[
                {
                    "adjusted_price": 190.0,
                    "average_price": 200.0,
                    "type_id": known_type.id,
                },
                {
                    "adjusted_price": 290.0,
                    "average_price": 300.0,
                    "type_id": unknown_type_id,
                },
                {
                    "adjusted_price": 390.0,
                    "average_price": 400.0,
                    "type_id": new_type.id,
                },
            ],
        )
        # when
        result = EveMarketPrice.objects.update_from_esi()
        # then
        self.assertEqual(result, 2)
        self.assertEqual(
            EveMarketPrice.objects.get(eve_type=known_type).average_price,
            Decimal("200.00"),
        )
        self.assertEqual(
            EveMarketPrice.objects.get(eve_type=new_type).average_price,
            Decimal("400.00"),
        )
        self.assertFalse(
            EveMarketPrice.objects.filter(eve_type_id=unknown_type_id).exists()
        )


class TestEveMarketPriceManagerCurrentPrices(AuthTestCase):
    """Test EveMarketPrice.objects.current_prices."""

    @staticmethod
    def _price(eve_type, average_price):
        EveMarketPrice.objects.create(
            eve_type=eve_type,
            average_price=Decimal(average_price),
            updated_at=timezone.now(),
        )

    def test_should_return_price_and_compressed_price(self):
        # given
        ore = ItemTypeFactory(name="Veldspar", volume=0.1)
        compressed = ItemTypeFactory(name="Compressed Veldspar", volume=0.001)
        self._price(ore, "9.93")
        self._price(compressed, "11.18")
        # when
        result = EveMarketPrice.objects.current_prices([ore])
        # then
        self.assertEqual(result, {ore.id: (9.93, 11.18)})

    def test_should_return_zero_for_missing_prices(self):
        # given
        ore = ItemTypeFactory(name="Kernite", volume=1.2)
        ItemTypeFactory(name="Compressed Kernite", volume=0.012)
        ice = ItemTypeFactory(name="Clear Icicle", volume=1000.0)
        self._price(ice, "201690.97")
        # when
        result = EveMarketPrice.objects.current_prices([ore, ice])
        # then
        self.assertEqual(result, {ore.id: (0, 0), ice.id: (201690.97, 0)})


class TestAggregateEntriesByOre(AuthTestCase):
    """Test BeltSurveySnapshot.objects.aggregate_entries_by_ore."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.session = BeltSessionFactory(owner=cls.user)

    def test_should_use_prices_at_snapshot_time(self):
        # given
        ore = ItemTypeFactory(name="Veldspar", volume=0.1)
        compressed = ItemTypeFactory(name="Compressed Veldspar", volume=0.001)
        snapshot = BeltSnapshotFactory(session=self.session)
        BeltSurveyEntryFactory(
            snapshot=snapshot,
            eve_type=ore,
            units=1000,
            volume_left=100.0,
            price=10.0,
            price_compressed=12.0,
        )
        # market prices changed after the snapshot
        EveMarketPrice.objects.create(
            eve_type=ore, average_price=Decimal("50.00"), updated_at=timezone.now()
        )
        EveMarketPrice.objects.create(
            eve_type=compressed,
            average_price=Decimal("60.00"),
            updated_at=timezone.now(),
        )
        # when
        result = self.session.br_snapshots.aggregate_entries_by_ore(
            entries=BeltSurveyEntry.objects.filter(snapshot=snapshot)
        )
        # then
        self.assertEqual(result["Veldspar"]["units"], 1000)
        self.assertEqual(result["Veldspar"]["price_per_m3"], 100)
        self.assertEqual(result["Veldspar"]["price_cmp_per_m3"], 120)
        self.assertEqual(result["Veldspar"]["price_unit"], 10)
        self.assertEqual(result["Veldspar"]["price_cmp_unit"], 12)

    def test_should_calculate_income_per_hour(self):
        # given
        ore = ItemTypeFactory(name="Glacial Mass", volume=1000)
        snapshot = BeltSnapshotFactory(session=self.session)
        BeltSurveyEntryFactory(
            snapshot=snapshot,
            eve_type=ore,
            units=370,
            volume_left=370000.0,
            price=122000.0,
            price_compressed=236000.0,
        )
        # when
        with patch(
            "beltradar.managers.beltradar.BeltSurveySnapshotQuerySet.current_rate_per_s",
            return_value=1717.0,
        ):
            result = self.session.br_snapshots.aggregate_entries_by_ore(
                entries=BeltSurveyEntry.objects.filter(snapshot=snapshot)
            )
        # then
        # 122 ISK/m3 and 236 ISK/m3 at 1,717 m3/s over 3,600 s
        self.assertEqual(result["Glacial Mass"]["income_per_h"], 754_106_400)
        self.assertEqual(result["Glacial Mass"]["income_cmp_per_h"], 1_458_763_200)

    def test_should_calculate_value_left(self):
        # given
        ore = ItemTypeFactory(name="Glacial Mass", volume=1000)
        snapshot = BeltSnapshotFactory(session=self.session)
        for units in (300, 70):
            BeltSurveyEntryFactory(
                snapshot=snapshot,
                eve_type=ore,
                units=units,
                volume_left=units * 1000.0,
                price=122000.0,
                price_compressed=209200.0,
            )
        # when
        result = self.session.br_snapshots.aggregate_entries_by_ore(
            entries=BeltSurveyEntry.objects.filter(snapshot=snapshot)
        )
        # then
        # 370 units left at 122,000 and 209,200 ISK per unit
        self.assertEqual(result["Glacial Mass"]["value_left"], 45_140_000)
        self.assertEqual(result["Glacial Mass"]["value_cmp_left"], 77_404_000)

    def test_should_calculate_no_value_without_price(self):
        # given
        ore = ItemTypeFactory(name="Glacial Mass", volume=1000)
        snapshot = BeltSnapshotFactory(session=self.session)
        BeltSurveyEntryFactory(
            snapshot=snapshot,
            eve_type=ore,
            units=370,
            volume_left=370000.0,
            price=None,
            price_compressed=None,
        )
        # when
        result = self.session.br_snapshots.aggregate_entries_by_ore(
            entries=BeltSurveyEntry.objects.filter(snapshot=snapshot)
        )
        # then
        self.assertEqual(result["Glacial Mass"]["price_cmp_unit"], 0)
        self.assertEqual(result["Glacial Mass"]["value_cmp_left"], 0)


class TestMinedValuePerSnapshot(AuthTestCase):
    """Test BeltSurveySnapshot.objects.mined_value_per_snapshot."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ore = ItemTypeFactory(name="Glacial Mass", volume=1000)
        cls.other_ore = ItemTypeFactory(name="Blue Ice", volume=1000)

    def _snapshot(self, session, minute, entries):
        snapshot = BeltSnapshotFactory(
            session=session,
            timestamp=timezone.now().replace(hour=10, minute=minute, second=0),
        )
        for eve_type, units, price_compressed in entries:
            BeltSurveyEntryFactory(
                snapshot=snapshot,
                eve_type=eve_type,
                units=units,
                volume_left=units * 1000.0,
                price=1.0,
                price_compressed=price_compressed,
            )
        return snapshot

    def test_should_return_nothing_without_snapshots(self):
        # given
        session = BeltSessionFactory(owner=self.user)
        # when / then
        self.assertEqual(session.br_snapshots.mined_value_per_snapshot(), [])

    def test_should_value_mined_units_with_compressed_price(self):
        # given
        session = BeltSessionFactory(owner=self.user)
        self._snapshot(session, 0, [(self.ore, 300, 200.0), (self.ore, 70, 200.0)])
        self._snapshot(session, 5, [(self.ore, 250, 210.0), (self.ore, 70, 210.0)])
        self._snapshot(session, 10, [(self.ore, 100, 210.0)])
        # when
        result = session.br_snapshots.mined_value_per_snapshot()
        # then
        # 50 units at 210 ISK, then 220 units at 210 ISK
        self.assertEqual(result, [0, 10_500, 46_200])

    def test_should_count_an_ore_type_that_is_gone(self):
        # given
        session = BeltSessionFactory(owner=self.user)
        self._snapshot(
            session, 0, [(self.ore, 100, 200.0), (self.other_ore, 10, 500.0)]
        )
        self._snapshot(session, 5, [(self.ore, 100, 200.0)])
        # when
        result = session.br_snapshots.mined_value_per_snapshot()
        # then
        # the mined out ore keeps the price of the older snapshot
        self.assertEqual(result, [0, 5_000])

    def test_should_not_count_ore_that_grew_or_has_no_price(self):
        # given
        session = BeltSessionFactory(owner=self.user)
        self._snapshot(session, 0, [(self.ore, 100, 200.0), (self.other_ore, 10, None)])
        self._snapshot(session, 5, [(self.ore, 150, 200.0), (self.other_ore, 5, None)])
        # when
        result = session.br_snapshots.mined_value_per_snapshot()
        # then
        self.assertEqual(result, [0, 0])
