"""Querysets and managers for the models in `models/beltradar.py`."""

# Standard Library
import statistics
from typing import TYPE_CHECKING

# Django
from django.db import models
from django.utils import timezone

# Alliance Auth (External Libs)
from eve_sde.models import ItemType

# AA Belt Radar
from beltradar.app_settings import BELT_RADAR_BULK_BATCH_SIZE
from beltradar.constants import ARRAY_ORE, ICE_ORE, NORMAL_ORE, PAUSE_RATE_FACTOR
from beltradar.helpers.eveonline import get_icon_render_url
from beltradar.managers.general import AccessManager, AccessQuerySet
from beltradar.models.helper.choices import BeltSizeChoice, BeltTypeChoice
from beltradar.providers import esi, logger

if TYPE_CHECKING:
    # Alliance Auth
    from esi.stubs import MarketsPricesGetItem

    # AA Belt Radar
    from beltradar.models import BeltSurveyEntry as BeltSurveyEntryContext
    from beltradar.models import BeltSurveySession as SessionContext
    from beltradar.models import BeltSurveySnapshot as BeltSurveySnapshotContext
    from beltradar.models import BeltTimer as BeltTimerContext
    from beltradar.models import EveMarketPrice as EveTypePriceContext


class SessionQuerySet(AccessQuerySet["SessionContext"]):
    """QuerySet with access control methods for Belt Survey Session model."""

    pass  # pylint: disable=unnecessary-pass


class SessionManager(AccessManager["SessionContext"]):
    """Manager with access control methods for Belt Survey Session model."""

    def get_queryset(self) -> SessionQuerySet:
        return SessionQuerySet(self.model, using=self._db)


class BeltTimerQuerySet(AccessQuerySet["BeltTimerContext"]):
    """QuerySet with access control methods for Belt Timer model."""

    pass  # pylint: disable=unnecessary-pass


class BeltTimerManager(AccessManager["BeltTimerContext"]):
    """Manager with access control methods for Belt Timer model."""

    def get_queryset(self) -> BeltTimerQuerySet:
        return BeltTimerQuerySet(self.model, using=self._db)


class BeltSurveyEntryQuerySet(models.QuerySet["BeltSurveyEntryContext"]):
    pass


class BeltSurveyEntryManager(models.Manager["BeltSurveyEntryContext"]):
    pass


class BeltSurveySnapshotQuerySet(models.QuerySet["BeltSurveySnapshotContext"]):
    @staticmethod
    def _resolve_belt_size(volume_left, size_volumes):
        """Return the size whose documented total volume is closest."""
        return min(size_volumes, key=lambda size: abs(volume_left - size[0]))[1]

    @staticmethod
    def _contains_ore_variant(ore_names: set[str], ore_list: list[str]) -> bool:
        """Return whether names include a base ore or one of its named variants."""
        normalized_base_names = {ore_name.casefold() for ore_name in ore_list}
        return any(
            ore_name == base_name or ore_name.startswith(f"{base_name} ")
            for ore_name in ore_names
            for base_name in normalized_base_names
        )

    def previous_snapshot(self, snapshot: "BeltSurveySnapshotContext"):
        """Get previous snapshot relative to the given snapshot."""
        return (
            self.filter(timestamp__lt=snapshot.timestamp).order_by("-timestamp").first()
        )

    def rate_per_s(self, first_snapshot=None, second_snapshot=None):
        """Calculate the mining rate between two snapshots."""
        if first_snapshot is None:
            first_snapshot = self.order_by("timestamp").first()
        if second_snapshot is None:
            second_snapshot = self.order_by("-timestamp").first()

        if first_snapshot is None or second_snapshot is None:
            return 0.0

        duration = (
            second_snapshot.timestamp - first_snapshot.timestamp
        ).total_seconds()
        if duration <= 0:
            return 0.0

        mined_m3 = first_snapshot.belt_size_m3 - second_snapshot.belt_size_m3
        if mined_m3 <= 0:
            return 0.0
        return round(mined_m3 / duration, 2)

    def _snapshot_intervals(self) -> list[tuple[float, float]]:
        """Return (seconds, mined m3) for each pair of consecutive snapshots."""
        points = list(
            self.order_by("timestamp")
            .annotate(volume=models.Sum("asteroids__volume_left"))
            .values_list("timestamp", "volume")
        )
        return [
            (
                (end - start).total_seconds(),
                float(volume_start or 0) - float(volume_end or 0),
            )
            for (start, volume_start), (end, volume_end) in zip(points, points[1:])
        ]

    def active_rate_per_s(self) -> float:
        """Mining rate in m3/s over the intervals in which actually mined, ignoring pauses."""
        intervals = [
            (seconds, mined)
            for seconds, mined in self._snapshot_intervals()
            if seconds > 0 and mined > 0
        ]
        if not intervals:
            return 0.0

        # A pause shows up as an interval whose rate is far below the typical one
        median_rate = statistics.median(mined / seconds for seconds, mined in intervals)
        active = [
            (seconds, mined)
            for seconds, mined in intervals
            if mined / seconds >= median_rate * PAUSE_RATE_FACTOR
        ]
        return sum(mined for _, mined in active) / sum(seconds for seconds, _ in active)

    def current_rate_per_s(self) -> float:
        """Rate of the latest interval (as in the traffic chart), or the active rate after a pause."""
        intervals = self._snapshot_intervals()
        if not intervals:
            return 0.0

        seconds, mined = intervals[-1]
        active_rate = self.active_rate_per_s()
        is_pause = (
            seconds <= 0
            or mined <= 0
            or mined / seconds < (active_rate * PAUSE_RATE_FACTOR)
        )
        if is_pause:
            return active_rate
        return mined / seconds

    def mined_value_per_snapshot(self) -> list[int]:
        """Compressed ISK value mined since the previous snapshot, one value per snapshot.

        Per ore type, the units that disappeared since the previous snapshot are
        valued at the compressed unit price stored with the newer snapshot (falling
        back to the older one). Ore types that grew are not counted, so price
        changes and newly scanned asteroids do not show up as mined value.
        The first snapshot has nothing to compare with and gets 0.
        """
        snapshot_ids = list(self.order_by("timestamp").values_list("pk", flat=True))
        rows = (
            self.order_by()
            .values("pk", "asteroids__eve_type_id")
            .annotate(
                units=models.Sum("asteroids__units"),
                price=models.Max("asteroids__price_compressed"),
            )
        )
        ores: dict[int, dict[int, tuple[int, float]]] = {pk: {} for pk in snapshot_ids}
        for row in rows:
            if row["asteroids__eve_type_id"] is None:
                continue
            ores[row["pk"]][row["asteroids__eve_type_id"]] = (
                row["units"] or 0,
                row["price"] or 0.0,
            )

        mined_values = [0] if snapshot_ids else []
        for previous_pk, current_pk in zip(snapshot_ids, snapshot_ids[1:]):
            previous, current = ores[previous_pk], ores[current_pk]
            value = 0.0
            for eve_type_id, (units_before, price_before) in previous.items():
                units_now, price_now = current.get(eve_type_id, (0, 0.0))
                mined_units = units_before - units_now
                if mined_units > 0:
                    value += mined_units * (price_now or price_before)
            mined_values.append(int(value))
        return mined_values

    def belt_size_m3(self):
        """Get the total volume_left for all entries in this queryset."""
        belt_size = self.aggregate(total_volume=models.Sum("asteroids__volume_left"))[
            "total_volume"
        ]
        return float(belt_size) if belt_size is not None else 0.0

    def duration(
        self,
        first_entry: "BeltSurveyEntryContext",
        last_entry: "BeltSurveyEntryContext",
    ):
        """Calculate the duration in seconds for this queryset."""
        if first_entry is None:
            return 0.0
        if last_entry is None:
            return 0.0
        return (last_entry.timestamp - first_entry.timestamp).total_seconds()

    def rate_per_s_for_snapshot(self, snapshot: "BeltSurveySnapshotContext"):
        """Calculate the mining rate in m3/s for a specific snapshot."""
        previous_snapshot = self.previous_snapshot(snapshot)
        if previous_snapshot is None:
            return 0.0
        return self.rate_per_s(
            first_snapshot=previous_snapshot, second_snapshot=snapshot
        )

    def session_progress_percentage(
        self,
        asteroids: "BeltSurveyEntryQuerySet",
        remaining_asteroids: "BeltSurveyEntryQuerySet",
    ):
        """Calculate the progress percentage of the belt survey."""
        initial_volume = (
            asteroids.aggregate(models.Sum("volume_left"))["volume_left__sum"] or 0
        )
        current_volume = (
            remaining_asteroids.aggregate(models.Sum("volume_left"))["volume_left__sum"]
            or 0
        )

        if initial_volume <= 0:
            return 0.0

        progress_percentage = ((initial_volume - current_volume) / initial_volume) * 100
        return progress_percentage

    def session_finish_eta(
        self,
        remaining_asteroids: "BeltSurveyEntryQuerySet",
    ):
        """Estimate the finish time from the remaining volume and the current mining rate."""
        rate_m3 = self.current_rate_per_s()
        if rate_m3 <= 0:
            return None

        remaining_m3 = (
            remaining_asteroids.aggregate(models.Sum("volume_left"))["volume_left__sum"]
            or 0
        )
        eta_seconds = remaining_m3 / rate_m3

        # If the estimated time is less than or equal to zero, return None
        if eta_seconds <= 0:
            return None

        return remaining_asteroids.first().snapshot.timestamp + timezone.timedelta(
            seconds=eta_seconds
        )

    # pylint: disable=too-many-return-statements
    def session_resolve_belt(self) -> tuple[BeltTypeChoice, BeltSizeChoice] | None:
        """Resolve the belt type based on the first snapshot entries."""
        asteroids = self.filter(asteroids__volume_left__gt=0)
        ore_names = set(asteroids.values_list("asteroids__eve_type__name", flat=True))
        if not ore_names:
            return (None, None)

        ore_names = {ore_name.casefold() for ore_name in ore_names}
        volume_left = asteroids.belt_size_m3()

        # Check for Ice ores
        if self._contains_ore_variant(ore_names, ICE_ORE):
            return BeltTypeChoice.ICE_BELT, BeltSizeChoice.ICE

        # Check for Array ores
        if self._contains_ore_variant(ore_names, ARRAY_ORE):
            return (
                BeltTypeChoice.ARRAY_BELT,
                self._resolve_belt_size(
                    volume_left,
                    (
                        (1_000_000, BeltSizeChoice.SMALL),
                        (4_000_000, BeltSizeChoice.MEDIUM),
                        (10_000_000, BeltSizeChoice.LARGE),
                    ),
                ),
            )

        # Check for Mercoxit ores
        if any(ore_name.startswith("mercoxit") for ore_name in ore_names):
            return (
                BeltTypeChoice.MERCOXIT_BELT,
                self._resolve_belt_size(
                    volume_left,
                    (
                        (10_000, BeltSizeChoice.SMALL),
                        (40_000, BeltSizeChoice.MEDIUM),
                        (240_000, BeltSizeChoice.LARGE),
                        (960_000, BeltSizeChoice.ENORMOUS),
                    ),
                ),
            )

        # Check for Normal ores
        if self._contains_ore_variant(ore_names, NORMAL_ORE):
            return (
                BeltTypeChoice.ASTEROID_BELT,
                self._resolve_belt_size(
                    volume_left,
                    (
                        (340_000, BeltSizeChoice.SMALL),
                        (1_180_000, BeltSizeChoice.MEDIUM),
                        (1_880_000, BeltSizeChoice.LARGE),
                        (3_210_000, BeltSizeChoice.ENORMOUS),
                        (3_900_000, BeltSizeChoice.COLOSSAL),
                    ),
                ),
            )
        return (None, None)


class BeltSurveySnapshotManager(models.Manager["BeltSurveySnapshotContext"]):
    def get_queryset(self) -> BeltSurveySnapshotQuerySet:
        return BeltSurveySnapshotQuerySet(self.model, using=self._db)

    def previous_snapshot(self, snapshot: "BeltSurveySnapshotContext"):
        """Get the snapshot immediately before the given snapshot."""
        return self.get_queryset().previous_snapshot(snapshot)

    def rate_per_s(
        self,
        first_snapshot: "BeltSurveySnapshotContext" = None,
        second_snapshot: "BeltSurveySnapshotContext" = None,
    ):
        """Calculate the mining rate in m3/s between two snapshots."""
        return self.get_queryset().rate_per_s(
            first_snapshot=first_snapshot, second_snapshot=second_snapshot
        )

    def rate_per_s_for_snapshot(self, snapshot: "BeltSurveySnapshotContext"):
        """Calculate the mining rate in m3/s for a specific snapshot."""
        return self.get_queryset().rate_per_s_for_snapshot(snapshot=snapshot)

    def active_rate_per_s(self) -> float:
        """Calculate the mining rate in m3/s, ignoring pauses between snapshots."""
        return self.get_queryset().active_rate_per_s()

    def current_rate_per_s(self) -> float:
        """Calculate the current mining rate in m3/s, matching the traffic chart."""
        return self.get_queryset().current_rate_per_s()

    def mined_value_per_snapshot(self) -> list[int]:
        """Compressed ISK value mined since the previous snapshot, one value per snapshot."""
        return self.get_queryset().mined_value_per_snapshot()

    def session_progress_percentage(
        self,
        asteroids: "BeltSurveyEntryQuerySet",
        remaining_asteroids: "BeltSurveyEntryQuerySet",
    ):
        """Calculate the progress percentage of the belt survey."""
        return self.get_queryset().session_progress_percentage(
            asteroids, remaining_asteroids
        )

    def session_finish_eta(
        self,
        remaining_asteroids: "BeltSurveyEntryQuerySet",
    ) -> float | None:
        """Estimate the finish time based on the current mining rate."""
        return self.get_queryset().session_finish_eta(
            remaining_asteroids=remaining_asteroids
        )

    def session_resolve_belt(self) -> tuple[BeltTypeChoice, BeltSizeChoice] | None:
        """Resolve the belt type based on the last snapshot entries."""
        return self.get_queryset().session_resolve_belt()

    def aggregate_entries_by_ore(
        self, entries: models.QuerySet["BeltSurveyEntryContext"]
    ) -> dict[str, dict[str, object]]:
        """Aggregate survey entries by ore name, summing units, volume and value left.

        Prices are the market prices stored when the snapshot was created.
        Value left is units left times the price per unit.
        """
        entries = list(entries.select_related("eve_type"))
        rate_per_h = self.current_rate_per_s() * 3600

        aggregated: dict[str, dict[str, object]] = {}
        for entry in entries:
            ore_name = entry.eve_type.name if entry.eve_type else "Unknown"
            if ore_name not in aggregated:
                price_per_m3 = entry.price_per_m3(entry.price)
                price_cmp_per_m3 = entry.price_per_m3(entry.price_compressed)
                aggregated[ore_name] = {
                    "portrait": (
                        get_icon_render_url(type_id=entry.eve_type.id, as_html=True)
                        if entry.eve_type
                        else None
                    ),
                    "units": 0,
                    "volume_left": 0.0,
                    "price_unit": round(entry.price or 0),
                    "price_cmp_unit": round(entry.price_compressed or 0),
                    "price_per_m3": price_per_m3,
                    "price_cmp_per_m3": price_cmp_per_m3,
                    "value_left": 0,
                    "value_cmp_left": 0,
                    "income_per_h": int(price_per_m3 * rate_per_h),
                    "income_cmp_per_h": int(price_cmp_per_m3 * rate_per_h),
                }
            units = entry.units or 0
            aggregated[ore_name]["units"] += units
            aggregated[ore_name]["value_left"] += int(units * (entry.price or 0))
            aggregated[ore_name]["value_cmp_left"] += int(
                units * (entry.price_compressed or 0)
            )
            try:
                vol_left = float(getattr(entry, "volume_left", None) or 0.0)
            except (TypeError, ValueError):
                vol_left = 0.0
            aggregated[ore_name]["volume_left"] += max(0.0, vol_left)
        return aggregated


class EveTypePriceQuerySet(models.QuerySet["EveTypePriceContext"]):
    pass


class EveMarketPriceManager(models.Manager["EveTypePriceContext"]):
    def get_queryset(self) -> EveTypePriceQuerySet:
        return EveTypePriceQuerySet(self.model, using=self._db)

    def current_prices(
        self, eve_types: list[ItemType]
    ) -> dict[int, tuple[float, float]]:
        """Return the current average price of each type and of its compressed type.

        Since the compression rework one unit of ore compresses to exactly one
        compressed unit, so both prices are per unit of the raw type.
        Missing prices or compressed types count as 0.

        Returns:
            dict: type ID -> (price, compressed price)
        """
        type_ids_by_name = {eve_type.name: eve_type.id for eve_type in eve_types}
        compressed_ids = dict(
            ItemType.objects.filter(
                name__in=[f"Compressed {name}" for name in type_ids_by_name]
            ).values_list("name", "id")
        )
        all_type_ids = set(type_ids_by_name.values()) | set(compressed_ids.values())
        price_by_type_id = {
            type_id: float(price or 0)
            for type_id, price in self.filter(eve_type_id__in=all_type_ids).values_list(
                "eve_type_id", "average_price"
            )
        }
        return {
            type_id: (
                price_by_type_id.get(type_id, 0),
                price_by_type_id.get(compressed_ids.get(f"Compressed {name}"), 0),
            )
            for name, type_id in type_ids_by_name.items()
        }

    def update_from_esi(self) -> int:
        """Update or create EveMarketPrice from ESI data."""

        prices = self.fetch_data_from_esi()
        if not prices:
            logger.debug("No market price data fetched from ESI.")
            return 0

        updated_prices = self.update_objs_from_esi(prices)
        return updated_prices

    def fetch_data_from_esi(self) -> list["MarketsPricesGetItem"]:
        """Fetch market price data from ESI."""
        response = esi.client.Market.GetMarketsPrices().results(use_etag=False)
        return response

    def update_objs_from_esi(self, objs: list["MarketsPricesGetItem"]) -> int:
        """Update or create EveTypePrice objects from ESI data."""
        # pylint: disable=import-outside-toplevel
        # AA Belt Radar
        from beltradar.models import EveMarketPrice

        _update_price = []
        _new_price = []
        _esi_market_type_ids = {obj.type_id for obj in objs}
        _current_market_prices = {
            market_price.eve_type_id: market_price
            for market_price in EveMarketPrice.objects.filter(
                eve_type_id__in=_esi_market_type_ids
            )
        }
        _known_type_ids = set(
            ItemType.objects.filter(
                id__in=_esi_market_type_ids - _current_market_prices.keys()
            ).values_list("id", flat=True)
        )
        _unknown_type_ids = set()
        _now = timezone.now()
        for obj in objs:
            if obj.type_id in _current_market_prices:
                eve_market_type = _current_market_prices[obj.type_id]
                eve_market_type.average_price = obj.average_price
                eve_market_type.adjusted_price = obj.adjusted_price
                eve_market_type.updated_at = _now
                _update_price.append(eve_market_type)
            elif obj.type_id in _known_type_ids:
                eve_market_type = EveMarketPrice(
                    eve_type_id=obj.type_id,
                    average_price=obj.average_price,
                    adjusted_price=obj.adjusted_price,
                    updated_at=_now,
                )
                _new_price.append(eve_market_type)
            else:
                _unknown_type_ids.add(obj.type_id)

        if _unknown_type_ids:
            logger.warning(
                "Skipped market prices for %s types missing from the SDE: %s",
                len(_unknown_type_ids),
                sorted(_unknown_type_ids),
            )
        if _update_price:
            self.bulk_update(
                _update_price,
                fields=["average_price", "adjusted_price", "updated_at"],
                batch_size=BELT_RADAR_BULK_BATCH_SIZE,
            )
        if _new_price:
            self.bulk_create(
                _new_price, batch_size=BELT_RADAR_BULK_BATCH_SIZE, ignore_conflicts=True
            )
        return len(_update_price) + len(_new_price)
