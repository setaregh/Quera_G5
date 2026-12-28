"""Create all tables, with their rules, triggers, functions and rights.

Alembic generated the tables and indexes. Sequences, triggers, functions and rights are written by
hand, because Alembic does not detect them.

Revision ID: 0fe31b8ff737
Revises:
Create Date: 2026-12-28 07:30:25.769069+00:00
"""

import sqlalchemy as sa
from alembic import op

revision: str = "0fe31b8ff737"
down_revision: str | None = None
branch_labels: str | None = None
depends_on: str | None = None


SEQUENCES = (
    "CREATE SEQUENCE case_code_seq START WITH 101",
    "CREATE SEQUENCE report_code_seq START WITH 101",
    "CREATE SEQUENCE model_run_fence_seq",
)

FUNCTIONS = (
    # Used by every trigger. Each trigger states its own condition.
    """
    CREATE FUNCTION reject_row_change() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        RAISE EXCEPTION '% rejected on %', TG_OP, TG_TABLE_NAME
            USING ERRCODE = 'restrict_violation', CONSTRAINT = TG_NAME, TABLE = TG_TABLE_NAME;
    END $$
    """,
    # The web role cannot read password hashes. This returns one named account for login.
    """
    CREATE FUNCTION get_login_credentials(p_username text)
        RETURNS TABLE (user_id uuid, password_hash text, role text, is_active boolean)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
        SELECT u.id, u.password_hash, u.role, u.is_active
          FROM public.users AS u
         WHERE u.username = p_username
    $$
    """,
    # The web role cannot read private marks. This returns them only for an active operator.
    """
    CREATE FUNCTION get_private_marks(p_item_id uuid, p_operator_id uuid)
        RETURNS TABLE (report_id uuid, private_mark text)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
        SELECT r.id, r.private_mark
          FROM public.driver_reports AS r
         WHERE r.item_id = p_item_id
           AND EXISTS (SELECT 1 FROM public.users AS u
                        WHERE u.id = p_operator_id AND u.role = 'operator' AND u.is_active)
    $$
    """,
)

TRIGGERS = (
    """
    CREATE TRIGGER tr_reservations_ended_is_final BEFORE UPDATE ON reservations
        FOR EACH ROW WHEN (OLD.status <> 'active')
        EXECUTE FUNCTION reject_row_change()
    """,
    """
    CREATE TRIGGER tr_messages_final_is_immutable BEFORE UPDATE ON messages
        FOR EACH ROW WHEN (OLD.status <> 'streaming')
        EXECUTE FUNCTION reject_row_change()
    """,
    """
    CREATE TRIGGER tr_messages_text_only_grows BEFORE UPDATE ON messages
        FOR EACH ROW WHEN (OLD.status = 'streaming' AND NOT starts_with(NEW.content, OLD.content))
        EXECUTE FUNCTION reject_row_change()
    """,
    """
    CREATE TRIGGER tr_messages_reply_starts_streaming BEFORE INSERT ON messages
        FOR EACH ROW WHEN (NEW.sender_type = 'assistant' AND NEW.status <> 'streaming')
        EXECUTE FUNCTION reject_row_change()
    """,
    """
    CREATE TRIGGER tr_model_runs_ended_is_final BEFORE UPDATE ON model_runs
        FOR EACH ROW WHEN (OLD.status <> 'running')
        EXECUTE FUNCTION reject_row_change()
    """,
    """
    CREATE TRIGGER tr_model_runs_expired_lease_is_lost BEFORE UPDATE ON model_runs
        FOR EACH ROW WHEN (OLD.status = 'running' AND OLD.lease_expires_at <= clock_timestamp()
                           AND NEW.status NOT IN ('abandoned', 'cancelled'))
        EXECUTE FUNCTION reject_row_change()
    """,
    """
    CREATE TRIGGER tr_model_runs_live_lease_is_kept BEFORE UPDATE ON model_runs
        FOR EACH ROW WHEN (OLD.status = 'running' AND OLD.lease_expires_at > clock_timestamp()
                           AND NEW.status = 'abandoned')
        EXECUTE FUNCTION reject_row_change()
    """,
)

# app_user can already read and add rows in every new table. These statements narrow that where
# needed and list every column it may change. A column that is not listed is fixed after insert.
RIGHTS = (
    # Reading: everything except password_hash and private_mark. A table-wide right must be
    # removed first, because revoking a single column would have no effect.
    "REVOKE SELECT ON users, driver_reports FROM app_user",
    """
    GRANT SELECT (id, username, full_name, role, is_active, created_at, updated_at)
        ON users TO app_user
    """,
    """
    GRANT SELECT (id, tracking_code, item_id, item_is_merged, original_item_id, vehicle_id,
                  created_by_id, client_report_id, item_type, description, found_place, found_at,
                  created_at, updated_at)
        ON driver_reports TO app_user
    """,
    "GRANT EXECUTE ON FUNCTION get_login_credentials(text) TO app_user",
    "GRANT EXECUTE ON FUNCTION get_private_marks(uuid, uuid) TO app_user",
    # Adding rows
    "REVOKE INSERT ON alembic_version, users, trips FROM app_user",
    "REVOKE INSERT ON messages, case_events, model_runs FROM app_user",
    """
    GRANT INSERT (case_id, seq, sender_type, sender_id, client_message_id, content, status,
                  reply_to_id, event_id)
        ON messages TO app_user
    """,
    """
    GRANT INSERT (event_type, actor_id, client_action_id, case_id, reservation_id,
                  to_operator_id, item_id, target_item_id, reason)
        ON case_events TO app_user
    """,
    # Not status or fencing_token. SQLAlchemy names every other column, even when it is empty. The
    # check constraints still force a new run to be running, without an end reason.
    """
    GRANT INSERT (summary_id, message_id, worker_id, lease_expires_at, end_reason, first_token_ms,
                  total_ms, input_tokens, output_tokens)
        ON model_runs TO app_user
    """,
    # Changing rows
    """
    GRANT UPDATE (item_type, status, assigned_operator_id, version, last_message_seq,
                  close_outcome, close_reason, closed_at, updated_at)
        ON cases TO app_user
    """,
    """
    GRANT UPDATE (merged_into_id, merged_at, merged_by_id, version, updated_at)
        ON found_items TO app_user
    """,
    """
    GRANT UPDATE (item_id, vehicle_id, item_type, description, found_place, found_at,
                  private_mark, updated_at)
        ON driver_reports TO app_user
    """,
    "GRANT UPDATE (status, cancel_reason, ended_by_id, ended_at) ON reservations TO app_user",
    "GRANT UPDATE (content, status, updated_at) ON messages TO app_user",
    """
    GRANT UPDATE (status, item_details, open_points, next_question, version, reviewed_by_id,
                  reviewed_at, updated_at)
        ON summaries TO app_user
    """,
    """
    GRANT UPDATE (status, end_reason, lease_expires_at, first_token_ms, total_ms, input_tokens,
                  output_tokens)
        ON model_runs TO app_user
    """,
    # Administrator commands. This role cannot log in until the team approves them.
    """
    GRANT SELECT (id, username, full_name, role, is_active, created_at, updated_at)
        ON users TO app_provisioner
    """,
    """
    GRANT INSERT (username, password_hash, full_name, role, is_active) ON users TO app_provisioner
    """,
    """
    GRANT UPDATE (password_hash, full_name, is_active, updated_at) ON users TO app_provisioner
    """,
    """
    GRANT SELECT (id, passenger_id, vehicle_id, started_at, ended_at, created_at)
        ON trips TO app_provisioner
    """,
    "GRANT INSERT ON trips TO app_provisioner",
    """
    GRANT UPDATE (origin, destination, started_at, ended_at, vehicle_id)
        ON trips TO app_provisioner
    """,
    "GRANT SELECT, INSERT ON vehicles TO app_provisioner",
    """
    GRANT UPDATE (plate, model, color, driver_name, updated_at) ON vehicles TO app_provisioner
    """,
)


def upgrade() -> None:
    for statement in SEQUENCES:
        op.execute(statement)

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("username", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("full_name", sa.Text(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("role IN ('passenger', 'operator')", name=op.f("ck_users_role")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("username", name=op.f("uq_users_username")),
    )
    op.create_table(
        "vehicles",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("plate", sa.Text(), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("color", sa.Text(), nullable=False),
        sa.Column("driver_name", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vehicles")),
        sa.UniqueConstraint("plate", name=op.f("uq_vehicles_plate")),
    )
    op.create_table(
        "found_items",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("merged_into_id", sa.Uuid(), nullable=True),
        sa.Column("merged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("merged_by_id", sa.Uuid(), nullable=True),
        sa.Column(
            "is_merged",
            sa.Boolean(),
            sa.Computed("merged_into_id IS NOT NULL", persisted=True),
            nullable=False,
        ),
        sa.Column(
            "target_is_merged",
            sa.Boolean(),
            sa.Computed("CASE WHEN merged_into_id IS NOT NULL THEN false END", persisted=True),
            nullable=True,
        ),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("merged_into_id <> id", name=op.f("ck_found_items_not_self")),
        sa.CheckConstraint(
            "num_nonnulls(merged_into_id, merged_at, merged_by_id) IN (0, 3)",
            name=op.f("ck_found_items_merge_complete"),
        ),
        sa.ForeignKeyConstraint(
            ["merged_by_id"],
            ["users.id"],
            name=op.f("fk_found_items_merged_by_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["merged_into_id", "target_is_merged"],
            ["found_items.id", "found_items.is_merged"],
            name="fk_found_items_target_unmerged",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_found_items")),
        sa.UniqueConstraint("id", "is_merged", name="uq_found_items_id_is_merged"),
    )
    op.create_index(
        op.f("ix_found_items_merged_by_id"), "found_items", ["merged_by_id"], unique=False
    )
    op.create_index(
        op.f("ix_found_items_merged_into_id"), "found_items", ["merged_into_id"], unique=False
    )
    op.create_table(
        "trips",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("passenger_id", sa.Uuid(), nullable=False),
        sa.Column("vehicle_id", sa.Uuid(), nullable=False),
        sa.Column("origin", sa.Text(), nullable=False),
        sa.Column("destination", sa.Text(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("ended_at > started_at", name=op.f("ck_trips_time_order")),
        sa.ForeignKeyConstraint(
            ["passenger_id"], ["users.id"], name=op.f("fk_trips_passenger_id"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["vehicle_id"], ["vehicles.id"], name=op.f("fk_trips_vehicle_id"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_trips")),
    )
    op.create_index(
        op.f("ix_trips_passenger_id_ended_at"), "trips", ["passenger_id", "ended_at"], unique=False
    )
    op.create_index(
        op.f("ix_trips_vehicle_id_ended_at"), "trips", ["vehicle_id", "ended_at"], unique=False
    )
    op.create_table(
        "cases",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column(
            "tracking_code",
            sa.Text(),
            server_default=sa.text("'C-' || nextval('case_code_seq')"),
            nullable=False,
        ),
        sa.Column("trip_id", sa.Uuid(), nullable=False),
        sa.Column("item_type", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), server_default="assistant", nullable=False),
        sa.Column("assigned_operator_id", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("last_message_seq", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("close_outcome", sa.Text(), nullable=True),
        sa.Column("close_reason", sa.Text(), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(status = 'closed') = (closed_at IS NOT NULL) AND (status = 'closed') = (close_outcome IS NOT NULL)",
            name=op.f("ck_cases_closed"),
        ),
        sa.CheckConstraint(
            "CASE status WHEN 'in_progress' THEN assigned_operator_id IS NOT NULL WHEN 'closed' THEN true ELSE assigned_operator_id IS NULL END",
            name=op.f("ck_cases_operator"),
        ),
        sa.CheckConstraint(
            "close_outcome IN ('delivered', 'not_delivered')", name=op.f("ck_cases_outcome")
        ),
        sa.CheckConstraint(
            "close_outcome IS DISTINCT FROM 'not_delivered' OR close_reason IS NOT NULL",
            name=op.f("ck_cases_close_reason"),
        ),
        sa.CheckConstraint(
            "status IN ('assistant', 'waiting', 'in_progress', 'closed')",
            name=op.f("ck_cases_status"),
        ),
        sa.ForeignKeyConstraint(
            ["assigned_operator_id"],
            ["users.id"],
            name=op.f("fk_cases_assigned_operator_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["trip_id"], ["trips.id"], name=op.f("fk_cases_trip_id"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cases")),
        sa.UniqueConstraint("tracking_code", name=op.f("uq_cases_tracking_code")),
    )
    op.create_index(
        op.f("ix_cases_assigned_operator_id_status"),
        "cases",
        ["assigned_operator_id", "status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_cases_status_created_at"), "cases", ["status", "created_at"], unique=False
    )
    op.create_index(op.f("ix_cases_trip_id"), "cases", ["trip_id"], unique=False)
    op.create_table(
        "driver_reports",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column(
            "tracking_code",
            sa.Text(),
            server_default=sa.text("'F-' || nextval('report_code_seq')"),
            nullable=False,
        ),
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column(
            "item_is_merged", sa.Boolean(), sa.Computed("false", persisted=True), nullable=False
        ),
        sa.Column("original_item_id", sa.Uuid(), nullable=False),
        sa.Column("vehicle_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_id", sa.Uuid(), nullable=False),
        sa.Column("client_report_id", sa.Uuid(), nullable=False),
        sa.Column("item_type", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("found_place", sa.Text(), nullable=False),
        sa.Column("found_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("private_mark", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            name=op.f("fk_driver_reports_created_by_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["item_id", "item_is_merged"],
            ["found_items.id", "found_items.is_merged"],
            name="fk_driver_reports_item_unmerged",
        ),
        sa.ForeignKeyConstraint(
            ["original_item_id"],
            ["found_items.id"],
            name=op.f("fk_driver_reports_original_item_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["vehicle_id"],
            ["vehicles.id"],
            name=op.f("fk_driver_reports_vehicle_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_driver_reports")),
        sa.UniqueConstraint(
            "created_by_id", "client_report_id", name="uq_driver_reports_client_id"
        ),
        sa.UniqueConstraint("tracking_code", name=op.f("uq_driver_reports_tracking_code")),
    )
    op.create_index(op.f("ix_driver_reports_item_id"), "driver_reports", ["item_id"], unique=False)
    op.create_index(
        op.f("ix_driver_reports_item_type"), "driver_reports", ["item_type"], unique=False
    )
    op.create_index(
        op.f("ix_driver_reports_original_item_id"),
        "driver_reports",
        ["original_item_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_driver_reports_vehicle_id_found_at"),
        "driver_reports",
        ["vehicle_id", "found_at"],
        unique=False,
    )
    op.create_table(
        "internal_notes",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("author_id", sa.Uuid(), nullable=False),
        sa.Column("client_note_id", sa.Uuid(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["author_id"],
            ["users.id"],
            name=op.f("fk_internal_notes_author_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["case_id"], ["cases.id"], name=op.f("fk_internal_notes_case_id"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_internal_notes")),
        sa.UniqueConstraint("author_id", "client_note_id", name="uq_internal_notes_client_id"),
    )
    op.create_index(
        op.f("ix_internal_notes_case_id_created_at"),
        "internal_notes",
        ["case_id", "created_at"],
        unique=False,
    )
    op.create_table(
        "reservations",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.Text(), server_default="active", nullable=False),
        sa.Column("reserve_reason", sa.Text(), nullable=False),
        sa.Column("reserved_by_id", sa.Uuid(), nullable=False),
        sa.Column(
            "reserved_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
        sa.Column("ended_by_id", sa.Uuid(), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "live_item_is_merged",
            sa.Boolean(),
            sa.Computed("CASE WHEN status <> 'cancelled' THEN false END", persisted=True),
            nullable=True,
        ),
        sa.CheckConstraint(
            "(status = 'active') = (ended_at IS NULL) AND (status = 'active') = (ended_by_id IS NULL)",
            name=op.f("ck_reservations_ended"),
        ),
        sa.CheckConstraint(
            "(status = 'cancelled') = (cancel_reason IS NOT NULL)",
            name=op.f("ck_reservations_cancel_reason"),
        ),
        sa.CheckConstraint(
            "status IN ('active', 'cancelled', 'delivered')", name=op.f("ck_reservations_status")
        ),
        sa.ForeignKeyConstraint(
            ["case_id"], ["cases.id"], name=op.f("fk_reservations_case_id"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["ended_by_id"],
            ["users.id"],
            name=op.f("fk_reservations_ended_by_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["item_id", "live_item_is_merged"],
            ["found_items.id", "found_items.is_merged"],
            name="fk_reservations_live_item_unmerged",
        ),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["found_items.id"],
            name=op.f("fk_reservations_item_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reserved_by_id"],
            ["users.id"],
            name=op.f("fk_reservations_reserved_by_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reservations")),
        sa.UniqueConstraint("id", "case_id", name="uq_reservations_id_case"),
    )
    op.create_index(op.f("ix_reservations_case_id"), "reservations", ["case_id"], unique=False)
    op.create_index(
        op.f("ix_reservations_ended_by_id"), "reservations", ["ended_by_id"], unique=False
    )
    op.create_index(op.f("ix_reservations_item_id"), "reservations", ["item_id"], unique=False)
    op.create_index(
        op.f("ix_reservations_reserved_by_id"), "reservations", ["reserved_by_id"], unique=False
    )
    op.create_index(
        "uq_reservations_one_live_per_item",
        "reservations",
        ["item_id"],
        unique=True,
        postgresql_where=sa.text("status <> 'cancelled'"),
    )
    op.create_table(
        "case_events",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("client_action_id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=True),
        sa.Column("reservation_id", sa.Uuid(), nullable=True),
        sa.Column("to_operator_id", sa.Uuid(), nullable=True),
        sa.Column("item_id", sa.Uuid(), nullable=True),
        sa.Column("target_item_id", sa.Uuid(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(event_type = 'handed_off') = (to_operator_id IS NOT NULL)",
            name=op.f("ck_case_events_handoff"),
        ),
        sa.CheckConstraint(
            "(event_type = 'items_merged') = (case_id IS NULL)", name=op.f("ck_case_events_case")
        ),
        sa.CheckConstraint(
            "(event_type IN ('reserved', 'reservation_cancelled', 'delivered')) = (reservation_id IS NOT NULL)",
            name=op.f("ck_case_events_reservation"),
        ),
        sa.CheckConstraint(
            "event_type IN ('operator_requested', 'accepted', 'handed_off', 'reserved', 'reservation_cancelled', 'delivered', 'closed', 'items_merged')",
            name=op.f("ck_case_events_type"),
        ),
        sa.CheckConstraint(
            "event_type NOT IN ('reserved', 'reservation_cancelled') OR reason IS NOT NULL",
            name=op.f("ck_case_events_reason"),
        ),
        sa.CheckConstraint(
            "num_nonnulls(item_id, target_item_id) = CASE WHEN event_type = 'items_merged' THEN 2 ELSE 0 END",
            name=op.f("ck_case_events_items"),
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name=op.f("fk_case_events_actor_id"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["case_id"], ["cases.id"], name=op.f("fk_case_events_case_id"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["found_items.id"],
            name=op.f("fk_case_events_item_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reservation_id", "case_id"],
            ["reservations.id", "reservations.case_id"],
            name="fk_case_events_reservation_same_case",
        ),
        sa.ForeignKeyConstraint(
            ["target_item_id"],
            ["found_items.id"],
            name=op.f("fk_case_events_target_item_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["to_operator_id"],
            ["users.id"],
            name=op.f("fk_case_events_to_operator_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_case_events")),
        sa.UniqueConstraint(
            "actor_id", "client_action_id", "event_type", name="uq_case_events_action"
        ),
        sa.UniqueConstraint("id", "case_id", name="uq_case_events_id_case"),
    )
    op.create_index(
        op.f("ix_case_events_case_id_created_at"),
        "case_events",
        ["case_id", "created_at"],
        unique=False,
    )
    op.create_index(op.f("ix_case_events_item_id"), "case_events", ["item_id"], unique=False)
    op.create_index(
        op.f("ix_case_events_reservation_id"), "case_events", ["reservation_id"], unique=False
    )
    op.create_index(
        op.f("ix_case_events_target_item_id"), "case_events", ["target_item_id"], unique=False
    )
    op.create_index(
        op.f("ix_case_events_to_operator_id"), "case_events", ["to_operator_id"], unique=False
    )
    op.create_index(
        "uq_case_events_once_per_reservation",
        "case_events",
        ["reservation_id", "event_type"],
        unique=True,
        postgresql_where=sa.text(
            "event_type IN ('reserved', 'reservation_cancelled', 'delivered')"
        ),
    )
    op.create_table(
        "messages",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("sender_type", sa.Text(), nullable=False),
        sa.Column("sender_id", sa.Uuid(), nullable=True),
        sa.Column("client_message_id", sa.Uuid(), nullable=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("reply_to_id", sa.Uuid(), nullable=True),
        sa.Column("event_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "event_id IS NULL OR sender_type = 'system'", name=op.f("ck_messages_event")
        ),
        sa.CheckConstraint(
            "num_nonnulls(sender_id, client_message_id) = CASE WHEN sender_type IN ('passenger', 'operator') THEN 2 ELSE 0 END",
            name=op.f("ck_messages_human"),
        ),
        sa.CheckConstraint(
            "sender_type <> 'assistant' OR reply_to_id IS NOT NULL", name=op.f("ck_messages_reply")
        ),
        sa.CheckConstraint(
            "sender_type IN ('passenger', 'operator', 'assistant', 'system')",
            name=op.f("ck_messages_sender_type"),
        ),
        sa.CheckConstraint(
            "status IN ('streaming', 'complete', 'interrupted', 'failed') AND (sender_type = 'assistant' OR status = 'complete')",
            name=op.f("ck_messages_status"),
        ),
        sa.ForeignKeyConstraint(
            ["case_id"], ["cases.id"], name=op.f("fk_messages_case_id"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["event_id", "case_id"],
            ["case_events.id", "case_events.case_id"],
            name="fk_messages_event_same_case",
        ),
        sa.ForeignKeyConstraint(
            ["reply_to_id", "case_id"],
            ["messages.id", "messages.case_id"],
            name="fk_messages_reply_same_case",
        ),
        sa.ForeignKeyConstraint(
            ["sender_id"], ["users.id"], name=op.f("fk_messages_sender_id"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_messages")),
        sa.UniqueConstraint("case_id", "seq", name="uq_messages_case_seq"),
        sa.UniqueConstraint("event_id", name="uq_messages_event"),
        sa.UniqueConstraint("id", "case_id", name="uq_messages_id_case"),
        sa.UniqueConstraint("sender_id", "client_message_id", name="uq_messages_client_id"),
    )
    op.create_index(op.f("ix_messages_reply_to_id"), "messages", ["reply_to_id"], unique=False)
    op.create_index(
        "uq_messages_one_live_reply",
        "messages",
        ["reply_to_id"],
        unique=True,
        postgresql_where=sa.text(
            "sender_type = 'assistant' AND status IN ('streaming', 'complete')"
        ),
    )
    op.create_table(
        "summaries",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("last_message_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.Text(), server_default="generating", nullable=False),
        sa.Column("item_details", sa.Text(), nullable=True),
        sa.Column("open_points", sa.Text(), nullable=True),
        sa.Column("next_question", sa.Text(), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("reviewed_by_id", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "num_nonnulls(reviewed_by_id, reviewed_at) = CASE WHEN status IN ('approved', 'rejected') THEN 2 ELSE 0 END",
            name=op.f("ck_summaries_review"),
        ),
        sa.CheckConstraint(
            "status IN ('generating', 'draft', 'approved', 'rejected', 'failed')",
            name=op.f("ck_summaries_status"),
        ),
        sa.CheckConstraint(
            "status IN ('generating', 'failed') OR num_nonnulls(item_details, open_points, next_question) = 3",
            name=op.f("ck_summaries_text"),
        ),
        sa.ForeignKeyConstraint(
            ["case_id"], ["cases.id"], name=op.f("fk_summaries_case_id"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["last_message_id", "case_id"],
            ["messages.id", "messages.case_id"],
            name="fk_summaries_message_same_case",
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by_id"],
            ["users.id"],
            name=op.f("fk_summaries_reviewed_by_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_summaries")),
    )
    op.create_index(
        op.f("ix_summaries_case_id_created_at"),
        "summaries",
        ["case_id", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_summaries_last_message_id"), "summaries", ["last_message_id"], unique=False
    )
    op.create_index(
        op.f("ix_summaries_reviewed_by_id"), "summaries", ["reviewed_by_id"], unique=False
    )
    op.create_table(
        "model_runs",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("summary_id", sa.Uuid(), nullable=True),
        sa.Column("message_id", sa.Uuid(), nullable=True),
        sa.Column("worker_id", sa.Uuid(), nullable=False),
        sa.Column(
            "fencing_token",
            sa.BigInteger(),
            server_default=sa.text("nextval('model_run_fence_seq')"),
            nullable=False,
        ),
        sa.Column("status", sa.Text(), server_default="running", nullable=False),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_reason", sa.Text(), nullable=True),
        sa.Column("first_token_ms", sa.Integer(), nullable=True),
        sa.Column("total_ms", sa.Integer(), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(status = 'running') = (lease_expires_at IS NOT NULL)",
            name=op.f("ck_model_runs_lease"),
        ),
        sa.CheckConstraint(
            "CASE status "
            "WHEN 'running' THEN end_reason IS NULL "
            "WHEN 'succeeded' THEN end_reason IS NOT DISTINCT FROM 'completed' "
            "WHEN 'failed' THEN "
            "coalesce(end_reason IN ('provider_error', 'provider_timeout'), false) "
            "WHEN 'cancelled' THEN coalesce(end_reason IN ('passenger_stopped', "
            "'operator_took_over', 'replaced_by_retry', 'shutdown'), false) "
            "WHEN 'abandoned' THEN end_reason IS NOT DISTINCT FROM 'lease_expired' END",
            name=op.f("ck_model_runs_end_reason"),
        ),
        sa.CheckConstraint(
            "status IN ('running', 'succeeded', 'failed', 'cancelled', 'abandoned')",
            name=op.f("ck_model_runs_status"),
        ),
        sa.CheckConstraint(
            "least(first_token_ms, total_ms, input_tokens, output_tokens) >= 0",
            name=op.f("ck_model_runs_counts"),
        ),
        sa.CheckConstraint(
            "num_nonnulls(summary_id, message_id) = 1", name=op.f("ck_model_runs_one_parent")
        ),
        sa.ForeignKeyConstraint(
            ["message_id"],
            ["messages.id"],
            name=op.f("fk_model_runs_message_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["summary_id"],
            ["summaries.id"],
            name=op.f("fk_model_runs_summary_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_model_runs")),
        sa.UniqueConstraint("fencing_token", name=op.f("uq_model_runs_fencing_token")),
        sa.UniqueConstraint("message_id", name="uq_model_runs_message"),
        sa.UniqueConstraint("summary_id", name="uq_model_runs_summary"),
    )
    op.create_index(
        "ix_model_runs_expired_lease",
        "model_runs",
        ["lease_expires_at"],
        unique=False,
        postgresql_where=sa.text("status = 'running'"),
    )

    for statement in (*FUNCTIONS, *TRIGGERS, *RIGHTS):
        op.execute(statement)


def downgrade() -> None:
    """Remove everything, including all data. For development only."""
    for table in (
        "model_runs",
        "summaries",
        "messages",
        "case_events",
        "reservations",
        "internal_notes",
        "driver_reports",
        "cases",
        "trips",
        "found_items",
        "vehicles",
        "users",
    ):
        op.drop_table(table)

    for function in (
        "get_private_marks(uuid, uuid)",
        "get_login_credentials(text)",
        "reject_row_change()",
    ):
        op.execute(f"DROP FUNCTION {function}")

    for sequence in ("model_run_fence_seq", "report_code_seq", "case_code_seq"):
        op.execute(f"DROP SEQUENCE {sequence}")
