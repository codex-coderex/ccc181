"""SQL queries for SignalQ."""

from sqlalchemy import text

from models import db


WAITING_LIST = text("""
    SELECT t.id,
           u.name AS person,
           u.phone,
           u.email,
           s.name AS service,
           t.status,
           t.created_at,
           t.service_id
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
