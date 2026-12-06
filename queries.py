"""SQL queries for SignalQ."""

from sqlalchemy import text

from models import Ticket, db


WAITING_LIST = text("""
    SELECT t.id,
           u.name AS person,
           u.phone,
           u.email,
           s.name AS service,
           t.status,
           t.created_at,
           t.service_id,
           t.created_at < now() - (
               SELECT AVG(called_at - created_at)
               FROM tickets
               WHERE called_at IS NOT NULL
           ) AS waiting_long
    FROM tickets AS t
    JOIN users AS u ON u.id = t.user_id
    JOIN services AS s ON s.id = t.service_id
    WHERE t.status IN ('waiting', 'called')
      AND (
          CAST(:service_id AS integer) IS NULL
          OR t.service_id = :service_id
      )
    ORDER BY t.created_at, t.id
""")


def waiting_list(service_id=None):
    """Return active tickets with customer and service details."""
    return db.session.execute(
        WAITING_LIST, {"service_id": service_id}
    ).mappings().all()


POSITION = text("""
    WITH line AS (
        SELECT id,
               ROW_NUMBER() OVER (
                   PARTITION BY service_id
                   ORDER BY created_at, id
               ) AS position,
               COUNT(*) OVER (PARTITION BY service_id) AS in_line
        FROM tickets
        WHERE status = 'waiting'
    )
    SELECT position, in_line
    FROM line
    WHERE id = :ticket_id
""")


def queue_position(ticket_id):
    """Return a waiting ticket's position and line size, or (None, None)."""
    row = db.session.execute(POSITION, {"ticket_id": ticket_id}).first()
    if row is None:
        return None, None
    return row.position, row.in_line


DAILY_SUMMARY = text("""
    WITH daily AS (
        SELECT (created_at AT TIME ZONE 'Asia/Manila')::date AS day,
               COUNT(*) AS joined,
               COUNT(*) FILTER (WHERE status = 'served') AS served,
               COUNT(*) FILTER (WHERE status = 'no-show') AS no_show,
               COUNT(*) FILTER (WHERE status = 'left') AS left_queue
        FROM tickets
        WHERE CAST(:service_id AS integer) IS NULL OR service_id = :service_id
        GROUP BY 1
    )
    SELECT day,
           joined,
           served,
           no_show,
           left_queue,
           ROUND(100.0 * served / joined, 1) AS served_pct
    FROM daily
    ORDER BY day DESC
    LIMIT 7
""")


def daily_summary(service_id=None):
    """Return daily ticket outcomes, optionally limited to one service."""
    return db.session.execute(
        DAILY_SUMMARY, {"service_id": service_id}
    ).mappings().all()


SERVICES_TODAY = text("""
    SELECT s.name,
           COUNT(t.id) AS tickets,
           AVG(t.called_at - t.created_at) AS avg_wait
    FROM services AS s
    LEFT JOIN tickets AS t
           ON t.service_id = s.id
          AND (t.created_at AT TIME ZONE 'Asia/Manila')::date
              = (now() AT TIME ZONE 'Asia/Manila')::date
    GROUP BY s.name
    ORDER BY tickets DESC, s.name
""")


def services_today():
    """Return today's ticket count and average completed wait for each service."""
    return db.session.execute(SERVICES_TODAY).mappings().all()


def call_next(service_id=None):
    """Call the oldest waiting ticket for a service. Two staff can never get the same one."""
    stmt = (
        db.select(Ticket)
        .filter_by(status="waiting")
        .order_by(Ticket.created_at, Ticket.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if service_id is not None:
        stmt = stmt.where(Ticket.service_id == service_id)

    try:
        t = db.session.scalars(stmt).first()
        if t is None:
            db.session.rollback()
            return None

        t.status = "called"
        t.called_at = db.func.now()
        t.assigned_counter = 1
        db.session.commit()
        return t
    except Exception:
        db.session.rollback()
        raise
