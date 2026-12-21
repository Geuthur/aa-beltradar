# Standard Library
from http import HTTPStatus

# Third Party
from ninja import NinjaAPI

# Django
from django.core.exceptions import ObjectDoesNotExist
from django.db import models, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

# Alliance Auth (External Libs)
from eve_sde.models import ItemType

# AA Belt Radar
from beltradar import forms
from beltradar.api import schema
from beltradar.api.helpers.actions import (
    get_snapshot_add_action,
    get_snapshot_delete_action,
)
from beltradar.api.helpers.charts import (
    generate_apex_chart_mining_data,
    generate_apex_chart_traffic_data,
)
from beltradar.api.helpers.core import (
    get_manage_session_or_none,
    get_session_or_none,
)
from beltradar.models.beltradar import (
    BeltSurveyEntry,
    BeltSurveySession,
    BeltSurveySnapshot,
    EveMarketPrice,
    generate_unique_public_id,
)


class BeltRadarApiEndpoints:
    tags = ["Survey"]

    # pylint: disable=too-many-statements
    def __init__(self, api: NinjaAPI):
        @api.get(
            "view/session/{public_id}/snapshot/last_snapshot/",
            response={
                HTTPStatus.OK: schema.SnapShotSchema,
                HTTPStatus.FORBIDDEN: schema.ErrorSchema,
                HTTPStatus.NOT_FOUND: schema.ErrorSchema,
            },
            tags=self.tags,
        )
        def get_snapshot(request, public_id: str, identifier: str | None = None):
            """
            Get the last snapshot or a specific snapshot by identifier for the given session.

            Args:
                public_id (str): The public ID of the survey session.
                identifier (str, optional): The identifier of a specific snapshot.
            Returns:
                200: The snapshot for the given session in the API response format.
                403: An error message if the user does not have permission to access the survey session.
                404: An error message if the survey session is not found.
            """
            # pylint: disable=duplicate-code
            # Check if the survey session exists
            try:
                session = BeltSurveySession.objects.get(public_id=public_id)
            except ObjectDoesNotExist:
                return HTTPStatus.NOT_FOUND, {
                    "error": _("Belt Session not found or not public.")
                }

            snapshots_qs = session.br_snapshots.annotate(
                asteroid_count=models.Count("asteroids", distinct=True)
            ).order_by("-timestamp")

            if identifier:
                snapshot = snapshots_qs.filter(identifier=identifier).first()
                if not snapshot:
                    snapshot = snapshots_qs.first()
            else:
                snapshot = snapshots_qs.first()

            snapshots_summary = [
                schema.SnapshotSummarySchema(
                    identifier=s.identifier,
                    timestamp=s.timestamp,
                    asteroid_count=s.asteroid_count,
                )
                for s in snapshots_qs
            ]

            if not snapshot:
                perms = get_session_or_none(request=request, public_id=public_id)[0]
                add_button = (
                    get_snapshot_add_action(
                        request=request, public_id=session.public_id
                    )
                    if perms
                    else None
                )
                return HTTPStatus.OK, schema.SnapShotSchema(
                    snapshots=snapshots_summary,
                    actions=(
                        schema.ActionSchema(create=add_button) if add_button else None
                    ),
                )

            # Aggregate data for the selected snapshot
            aggregated_items = session.br_snapshots.aggregate_entries_by_ore(
                entries=snapshot.asteroids.all()
            )

            # Create a list of survey entries for the current user, ordered by timestamp
            ore_list: list[schema.OreSchema] = []
            for ore_name, ore_data in aggregated_items.items():
                ore_data = schema.OreSchema(
                    portrait=ore_data["portrait"],
                    name=ore_name,
                    units=ore_data["units"],
                    volume_m3=ore_data["volume_left"],
                    price_isk=ore_data["price_unit"],
                    price_compressed=ore_data["price_cmp_unit"],
                    value_left=ore_data["value_left"],
                    value_cmp_left=ore_data["value_cmp_left"],
                    income_per_h=ore_data["income_per_h"],
                    income_cmp_per_h=ore_data["income_cmp_per_h"],
                )
                ore_list.append(ore_data)

            return HTTPStatus.OK, schema.SnapShotSchema(
                snapshot=schema.SnapShotDataSchema(
                    identifier=snapshot.identifier,
                    first_timestamp=session.first_timestamp,
                    last_timestamp=snapshot.timestamp,
                ),
                snapshots=snapshots_summary,
                ore_list=ore_list,
                charts=generate_apex_chart_mining_data(session=session),
                traffic=generate_apex_chart_traffic_data(session=session),
                actions=schema.ActionSchema(
                    create=get_snapshot_add_action(
                        request=request,
                        public_id=session.public_id,
                    ),
                    delete=get_snapshot_delete_action(
                        request=request,
                        public_id=session.public_id,
                        identifier=snapshot.identifier,
                    ),
                ),
            )

        @api.post(
            "manage/delete-snapshot/{public_id}/snapshot/{identifier}/",
            response={
                HTTPStatus.OK: dict,
                HTTPStatus.FORBIDDEN: schema.ErrorSchema,
                HTTPStatus.NOT_FOUND: schema.ErrorSchema,
            },
            tags=self.tags,
        )
        def delete_snapshot(request, public_id: str, identifier: str):
            """
            Delete all survey entries for a specific snapshot in a survey session.

            This Endpoint allows users to delete all entries associated with a specific snapshot timestamp within a survey session.
            The user must have permission to delete the survey session, and the survey session must exist.

            Args:
                public_id (str): The public UUID of the survey session.
                identifier (str): The identifier of the snapshot to delete.
            Returns:
                200: A success message indicating the snapshot was deleted.
                403: An error message if the user does not have permission or the session is not found.
                404: An error message if no entries are found for the given snapshot.
            """
            # Only the owner or an admin may delete a snapshot, seeing the session is not enough
            perms, session = get_manage_session_or_none(
                request=request,
                public_id=public_id,
            )

            # pylint: disable=duplicate-code
            if perms is False:
                return HTTPStatus.FORBIDDEN, {"error": _("Permission Denied.")}
            # pylint: disable=duplicate-code
            if perms is None:
                return HTTPStatus.NOT_FOUND, {
                    "error": _("Requested resource not found.")
                }

            deleted_count = session.br_snapshots.filter(identifier=identifier).delete()[
                0
            ]
            if deleted_count == 0:
                msg = _("No entries found for the given snapshot.")
                return HTTPStatus.NOT_FOUND, {"error": msg}

            # If entries were deleted successfully, return a success message
            msg = _("Snapshot deleted successfully.")
            return HTTPStatus.OK, {"success": True, "message": msg}

        # pylint: disable=too-many-branches, too-many-return-statements
        @api.post(
            "manage/add-survey-entry/{public_id}/",
            response={
                HTTPStatus.OK: dict,
                HTTPStatus.BAD_REQUEST: schema.ErrorSchema,
                HTTPStatus.FORBIDDEN: schema.ErrorSchema,
                HTTPStatus.NOT_FOUND: schema.ErrorSchema,
            },
            tags=self.tags,
        )
        def add_snapshot(request, public_id: str):  # pylint: disable=too-many-locals
            """
            Add a snapshot to a session.

            This Endpoint allows users to add a new snapshot to an existing session.
            The user must have permission to add snapshots to the session, and the session must exist.

            Args:
                public_id (str): The public UUID of the session.
                parsed_data: A JSON object containing the snapshot data, including ore name, units, volume, price, timestamp, and snapshot identifier.
            Returns:
                200: A success message indicating the snapshot was added.
                400: An error message if the input data is invalid or cannot be parsed.
                403: An error message if the user does not have permission or the session is not found.
                404: An error message if the session is not found.
            """
            # Everyone who sees the session may add snapshots (shared surveying of public sessions)
            perms, session = get_session_or_none(
                request=request,
                public_id=public_id,
            )
            # pylint: disable=duplicate-code
            if perms is False:
                return HTTPStatus.FORBIDDEN, {"error": _("Permission Denied.")}
            # pylint: disable=duplicate-code
            if perms is None:
                return HTTPStatus.NOT_FOUND, {
                    "error": _("Requested resource not found.")
                }

            # Validate the form data purely using request.POST
            form = forms.AddSnapshotForm(data=request.POST)
            if not form.is_valid():
                try:
                    msg = form.errors.as_json(escape_html=False)
                except IndexError:
                    msg = _(
                        "Invalid input data. Please check the format and try again."
                    )
                return HTTPStatus.BAD_REQUEST, {"error": msg}

            snapshot_asteroids = []
            snapshot_data: schema.OreSchemaResponse = form.cleaned_data.get(
                "raw_data", None
            )

            # If no valid entries were parsed from the input data, return an error message
            if not snapshot_data or not snapshot_data.ore_list:
                msg = _("No valid entries to add. Errors:") + " , ".join(
                    snapshot_data.errors if snapshot_data else ["No data"]
                )
                return HTTPStatus.BAD_REQUEST, {"error": msg}

            missing_types = []
            unique_names = {item.name for item in snapshot_data.ore_list}

            # Fetch all relevant ItemType records in a single query to minimize database hits
            eve_types = list(ItemType.objects.filter(name__in=unique_names))
            eve_type_ids = {eve_type.name: eve_type.id for eve_type in eve_types}
            # Store the market prices at snapshot time
            prices = EveMarketPrice.objects.current_prices(eve_types)

            # Create a set of existing type names for quick lookup
            existing_type_names = set(eve_type_ids.keys())

            for item in snapshot_data.ore_list:
                if item.name not in existing_type_names:
                    missing_types.append(item.name)
                    continue  # skip items with missing types

                eve_type_id = eve_type_ids[item.name]
                price, price_compressed = prices[eve_type_id]

                snapshot_asteroids.append(
                    {
                        "eve_type_id": eve_type_id,
                        "units": item.units,
                        "volume_left": item.volume_m3,
                        "price": price,
                        "price_compressed": price_compressed,
                        "note": (
                            f"Added via batch import. Missing types: {', '.join(missing_types)}"
                            if missing_types
                            else "Added via batch import."
                        ),
                    }
                )

            if snapshot_asteroids:
                with transaction.atomic():
                    snapshot = BeltSurveySnapshot.objects.create(
                        session=session,
                        recorded_by=request.user,
                        timestamp=timezone.now(),
                        identifier=generate_unique_public_id(length=12),
                    )
                    snapshot_asteroids = [
                        BeltSurveyEntry(snapshot=snapshot, **entry_data)
                        for entry_data in snapshot_asteroids
                    ]
                    BeltSurveyEntry.objects.bulk_create(snapshot_asteroids)
                    snapshot.asteroids.set(
                        BeltSurveyEntry.objects.filter(snapshot=snapshot)
                    )
                    # Only the owner or an admin may trigger the timer of a session;
                    # snapshots of other viewers are stored but never set the timer.
                    can_manage = (
                        BeltSurveySession.objects.manage_to(request.user)
                        .filter(pk=session.pk)
                        .exists()
                    )
                    if can_manage and session.is_auto_timer_ready:
                        # Create the Belt Timer once the belt is nearly depleted.
                        session.create_belt_timer()
                return HTTPStatus.OK, {
                    "success": True,
                    "message": _("Snapshot added successfully."),
                }
            msg = (
                _("No valid entries to add. Missing types:")
                + " , ".join(missing_types)
                + ". Errors: "
                + ", ".join(snapshot_data.errors if snapshot_data else ["No data"])
            )
            return HTTPStatus.BAD_REQUEST, {"error": msg}
