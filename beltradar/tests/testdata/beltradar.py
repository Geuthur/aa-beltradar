# Standard Library
import secrets

# Third Party
import factory

# Alliance Auth (External Libs)
from evesde_factory.allianceauth import (
    BaseMetaFactory,
    EveCharacterFactory,
    UserFactory,
)
from evesde_factory.eve_sde import ItemTypeFactory
from evesde_factory.utils import add_character_to_user

# AA Belt Radar
from beltradar.models import BeltSurveyEntry, BeltSurveySession, BeltTimer
from beltradar.models.beltradar import BeltSurveySnapshot
from beltradar.models.general import UserSettings
from beltradar.models.helper.choices import BeltSizeChoice, BeltTypeChoice


class UserMainFactory(UserFactory):
    """Generate a User object with a main character and default permissions for Belt Radar."""

    permissions__ = ["beltradar.basic_access"]
    scopes__ = ["publicData"]

    @factory.post_generation
    def main_character(obj, create, _, **kwargs):
        if not create:
            return
        if "character" in kwargs:
            character = kwargs["character"]
        else:
            character_name = f"{obj.first_name} {obj.last_name}"
            character = EveCharacterFactory(character_name=character_name)

        add_character_to_user(
            user=obj,
            character=character,
            is_main=True,
            scopes=obj._main_character_scopes,
        )


class UserSettingsFactory(
    factory.django.DjangoModelFactory, metaclass=BaseMetaFactory[UserSettings]
):
    """Generate a UserSettings object."""

    class Meta:
        model = UserSettings
        django_get_or_create = ("user",)

    user = factory.SubFactory(UserMainFactory)
    disable_notifications = False


class BeltSessionFactory(
    factory.django.DjangoModelFactory, metaclass=BaseMetaFactory[BeltSurveySession]
):
    """Generate a BeltSurveySession object with default values."""

    class Meta:
        model = BeltSurveySession
        django_get_or_create = ("public_id", "owner")

    owner = factory.SubFactory(UserMainFactory)
    public_id = factory.Faker("uuid4")
    name = factory.Faker("sentence", nb_words=3)
    created_at = factory.Faker("date_time_this_year", tzinfo=None)
    is_public = False


class BeltSnapshotFactory(
    factory.django.DjangoModelFactory, metaclass=BaseMetaFactory[BeltSurveySnapshot]
):
    """Generate a BeltSurveySnapshot object with default values."""

    class Meta:
        model = BeltSurveySnapshot
        django_get_or_create = ("session", "identifier", "timestamp")

    session = factory.SubFactory(BeltSessionFactory)
    identifier = factory.LazyFunction(lambda: secrets.token_hex(6))
    recorded_by = factory.SubFactory(UserMainFactory)
    timestamp = factory.Faker("date_time_this_year", tzinfo=None)


class BeltSurveyEntryFactory(
    factory.django.DjangoModelFactory, metaclass=BaseMetaFactory[BeltSurveyEntry]
):
    """Generate a BeltSurveyEntry object with default values."""

    class Meta:
        model = BeltSurveyEntry
        django_get_or_create = ("snapshot", "eve_type", "units", "volume_left")

    snapshot = factory.SubFactory(BeltSnapshotFactory)
    eve_type = factory.SubFactory(ItemTypeFactory)
    units = factory.Faker("random_int", min=1, max=1000)
    volume_left = factory.Faker("random_int", min=1, max=10000)
    note = None
    price_compressed = None
    price = None

    @factory.post_generation
    def add_to_snapshot(obj, create, _, **kwargs):
        if create:
            obj.snapshot.asteroids.add(obj)


class BeltTimerFactory(
    factory.django.DjangoModelFactory, metaclass=BaseMetaFactory[BeltTimer]
):
    """Generate a BeltTimer object with default values."""

    class Meta:
        model = BeltTimer
        django_get_or_create = ("owner", "public_id")

    owner = factory.SubFactory(UserMainFactory)
    public_id = factory.Faker("uuid4")
    belt_id = factory.Faker("random_int", min=1, max=100)
    belt_name = factory.Faker("word")
    belt_size = factory.Faker(
        "random_element", elements=[choice[0] for choice in BeltSizeChoice.choices]
    )
    belt_type = factory.Faker(
        "random_element", elements=[choice[0] for choice in BeltTypeChoice.choices]
    )
    eta = None
    session = None

    is_public = False
    sent_notification = False
