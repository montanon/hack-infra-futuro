"""HIF-106: Postgres refuses a case state change that has no kernel event row (ADR-0018)

A case's state moves only through the generated kernel. The app is held to that by an import
contract and a structural test; these triggers hold everything else to it (scripts, migrations, a
raw SQL session):

- ``seia_case``: an UPDATE that changes ``state`` or ``version`` must bump the version by exactly 1,
  and ``case_event`` must already hold the row at ``seq = new version`` for this case, from the old
  state to the new one (a rejection keeps it), under the case's new ``kernel_sha256``. HIF-96's
  protocol inserts the event before the compare-and-set, so the row is there when this runs.
- ``case_event``: append-only; UPDATE, DELETE and TRUNCATE are refused. Removing history is a
  privileged act (``session_replication_role = replica``), as is disabling either trigger.

What the database does not check: that a transition is legal (the kernel decides that; a session
that fabricates an event row can still pass), a new case's initial state (``open_case`` chooses
it), and other columns of ``seia_case`` (``facts``, ``kernel_sha256`` alone). The event row is
looked up by ``seq``, not by transaction: UNIQUE (case_id, seq) means an older row at that seq
already belongs to an earlier version.

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATE_GUARD = """
CREATE FUNCTION seia_case_state_moves_only_through_the_kernel() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.state IS NOT DISTINCT FROM OLD.state AND NEW.version = OLD.version THEN
        RETURN NEW;
    END IF;
    IF NEW.version <> OLD.version + 1 THEN
        RAISE EXCEPTION 'case %: version must grow by 1 with a state change (% -> %); write through the case service',
            NEW.id, OLD.version, NEW.version
            USING ERRCODE = 'check_violation';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM case_event e
        WHERE e.case_id = NEW.id
          AND e.seq = NEW.version
          AND e.from_state = OLD.state
          AND COALESCE(e.to_state, e.from_state) = NEW.state
          AND e.kernel_sha256 = NEW.kernel_sha256
    ) THEN
        RAISE EXCEPTION 'case %: no kernel event at seq % from % to %; write through the case service',
            NEW.id, NEW.version, OLD.state, NEW.state
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;
CREATE TRIGGER seia_case_state_moves_only_through_the_kernel
    BEFORE UPDATE OF state, version ON seia_case
    FOR EACH ROW EXECUTE FUNCTION seia_case_state_moves_only_through_the_kernel();
"""

APPEND_ONLY = """
CREATE FUNCTION case_event_is_append_only() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'case_event is append-only: % refused', TG_OP
        USING ERRCODE = 'check_violation';
END
$$;
CREATE TRIGGER case_event_is_append_only
    BEFORE UPDATE OR DELETE ON case_event
    FOR EACH ROW EXECUTE FUNCTION case_event_is_append_only();
CREATE TRIGGER case_event_is_never_truncated
    BEFORE TRUNCATE ON case_event
    FOR EACH STATEMENT EXECUTE FUNCTION case_event_is_append_only();
"""


def upgrade() -> None:
    op.execute(STATE_GUARD)
    op.execute(APPEND_ONLY)


def downgrade() -> None:
    op.execute("DROP TRIGGER case_event_is_never_truncated ON case_event")
    op.execute("DROP TRIGGER case_event_is_append_only ON case_event")
    op.execute("DROP FUNCTION case_event_is_append_only()")
    op.execute("DROP TRIGGER seia_case_state_moves_only_through_the_kernel ON seia_case")
    op.execute("DROP FUNCTION seia_case_state_moves_only_through_the_kernel()")
