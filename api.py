import re

from flask import Blueprint, current_app, request, url_for
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException

from models import Service, Ticket, User, db
from queries import call_next, queue_position


api = Blueprint("api", __name__, url_prefix="/api/v1")


def problem(status, title, errors=None):
    """Every API error has the same shape: {"title": ..., "status": ..., "errors": {...}}."""
    body = {"title": title, "status": status}
    if errors:
        body["errors"] = errors
    return body, status


@api.errorhandler(HTTPException)
def http_error(e):
    return problem(e.code, e.name)


@api.app_errorhandler(404)
@api.app_errorhandler(405)
def routing_error(e):
    # A wrong URL or method never reaches the blueprint, so catch it app-wide
    # and answer in JSON only for API paths. Other pages keep Flask's HTML page.
    if api.url_prefix is not None and request.path.startswith(api.url_prefix):
        return problem(e.code, e.name)
    return e


@api.errorhandler(Exception)
def server_error(e):
    db.session.rollback()
    current_app.logger.exception(e)
    return problem(500, "Something went wrong.")


def service_json(s):
    return {"id": s.id, "name": s.name, "is_active": s.is_active}


def ticket_json(t):
    position, in_line = queue_position(t.id)
    return {
        "id": t.id,
        "status": t.status,
        "service_id": t.service_id,
        "service": t.service.name,
        "position": position,
        "in_line": in_line,
        "created_at": t.created_at.isoformat(),
        "called_at": t.called_at.isoformat() if t.called_at else None,
        "assigned_counter": t.assigned_counter,
    }


@api.get("/services")
def list_services():
    stmt = (
        db.select(Service)
        .filter_by(is_active=True)
        .order_by(Service.name)
    )
    return [service_json(s) for s in db.session.scalars(stmt)]


STATUSES = {"waiting", "called", "served", "no-show", "left"}


@api.get("/tickets")
def list_tickets():
    status = request.args.get("status", "waiting")
    if status not in STATUSES:
        return problem(400, f"Unknown status '{status}'.")

    raw_limit = request.args.get("limit")
    raw_offset = request.args.get("offset")
    raw_service_id = request.args.get("service_id")

    try:
        limit = int(raw_limit) if raw_limit is not None else 20
        offset = int(raw_offset) if raw_offset is not None else 0
        service_id = int(raw_service_id) if raw_service_id is not None else None
    except ValueError:
        return problem(400, "Page values and service_id must be integers.")

    limit = min(max(limit, 1), 100)
    offset = max(offset, 0)

    base = db.select(Ticket).filter_by(status=status)
    if service_id is not None:
        base = base.filter_by(service_id=service_id)

    total = db.session.scalar(
        db.select(func.count()).select_from(base.subquery())
    )
    items = db.session.scalars(
        base.order_by(Ticket.created_at, Ticket.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return {
        "items": [ticket_json(t) for t in items],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@api.get("/tickets/<int:ticket_id>")
def get_ticket(ticket_id):
    return ticket_json(db.get_or_404(Ticket, ticket_id))


def validate_ticket(data):
    errors = {}

    name = data.get("name")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 80:
        errors["name"] = "Required, up to 80 characters."

    phone = data.get("phone")
    if not isinstance(phone, str):
        errors["phone"] = "Enter a valid mobile number."
    else:
        digits = re.sub(r"[\s-]", "", phone.strip())
        if re.fullmatch(r"(?:\+?63|0)(9[0-9]{9})", digits) is None:
            errors["phone"] = "Enter a valid mobile number, like 09171234567."

    email = data.get("email", "")
    if email is None:
        email = ""
    if not isinstance(email, str):
        errors["email"] = "Enter a valid email address, or leave it blank."
    elif email.strip() and (
        len(email.strip()) > 120
        or re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()) is None
    ):
        errors["email"] = "Enter a valid email address, or leave it blank."

    service_id = data.get("service_id")
    if not isinstance(service_id, int) or isinstance(service_id, bool):
        errors["service_id"] = "Required integer."
    else:
        service = db.session.get(Service, service_id)
        if service is None or not service.is_active:
            errors["service_id"] = "Choose an active service."

    return errors


@api.post("/tickets")
def create_ticket():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return problem(400, "Body must be a JSON object.")

    errors = validate_ticket(data)
    if errors:
        return problem(422, "Invalid ticket.", errors)

    name = data["name"].strip()
    digits = re.sub(r"[\s-]", "", data["phone"].strip())
    match = re.fullmatch(r"(?:\+?63|0)(9[0-9]{9})", digits)
    if match is None:
        return problem(
            422,
            "Invalid ticket.",
            {"phone": "Enter a valid mobile number, like 09171234567."},
        )
    phone = "0" + match.group(1)
    email = data.get("email")
    email = email.strip().lower() if isinstance(email, str) else ""

    user = db.session.scalar(db.select(User).filter_by(phone=phone))
    if user is not None:
        active_ticket = db.session.scalar(
            db.select(Ticket).where(
                Ticket.user_id == user.id,
                Ticket.status.in_(["waiting", "called"]),
            )
        )
        if active_ticket is not None:
            return problem(
                409,
                "Customer already has an active ticket.",
                {"phone": f"Use active ticket #{active_ticket.id}."},
            )
    else:
        user = User(name=name, phone=phone, email=email or None)

    ticket = Ticket(user=user, service_id=data["service_id"])
    db.session.add(ticket)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return problem(
            409,
            "Customer already has an active ticket.",
            {"phone": "This customer may already have an active ticket."},
        )

    return (
        ticket_json(ticket),
        201,
        {"Location": url_for("api.get_ticket", ticket_id=ticket.id)},
    )


NEXT = {
    "waiting": {"called", "left", "no-show"},
    "called": {"served", "no-show"},
}


@api.patch("/tickets/<int:ticket_id>")
def update_ticket(ticket_id):
    ticket = db.get_or_404(Ticket, ticket_id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or "status" not in data:
        return problem(422, "Invalid change.", {"status": "Required."})

    new_status = data["status"]
    if not isinstance(new_status, str) or new_status not in STATUSES:
        return problem(
            422,
            "Invalid change.",
            {"status": f"Must be one of {sorted(STATUSES)}."},
        )

    if new_status not in NEXT.get(ticket.status, set()):
        return problem(409, f"Cannot go from {ticket.status} to {new_status}.")

    if new_status == "called":
        serving = db.session.scalar(
            db.select(Ticket).filter_by(status="called")
        )
        if serving is not None:
            return problem(409, "Another ticket is already called.")
        ticket.called_at = func.now()
        ticket.assigned_counter = 1

    ticket.status = new_status
    db.session.commit()
    return ticket_json(ticket)


def validate_service_name(name, service_id=None):
    errors = {}
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 60:
        errors["name"] = "Required, up to 60 characters."
    else:
        stmt = db.select(Service).where(
            func.lower(Service.name) == name.strip().lower()
        )
        if service_id is not None:
            stmt = stmt.where(Service.id != service_id)
        if db.session.scalar(stmt) is not None:
            errors["name"] = "A service with this name already exists."
    return errors


@api.post("/services")
def create_service():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return problem(400, "Body must be a JSON object.")

    errors = validate_service_name(data.get("name"))
    for field in data.keys() - {"name"}:
        errors[field] = "Unknown field."
    if errors:
        return problem(422, "Invalid service.", errors)

    service = Service(name=data["name"].strip())
    db.session.add(service)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return problem(
            422,
            "Invalid service.",
            {"name": "A service with this name already exists."},
        )

    return service_json(service), 201


@api.patch("/services/<int:service_id>")
def update_service(service_id):
    service = db.get_or_404(Service, service_id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return problem(400, "Body must be a JSON object.")

    errors = {}
    for field in data.keys() - {"name", "is_active"}:
        errors[field] = "Unknown field."
    if not data:
        errors["name"] = "Provide a name or is_active value."
    if "name" in data:
        errors.update(validate_service_name(data["name"], service.id))
    if "is_active" in data and not isinstance(data["is_active"], bool):
        errors["is_active"] = "Use true or false."
    if errors:
        return problem(422, "Invalid service change.", errors)

    if "name" in data:
        service.name = data["name"].strip()
    if "is_active" in data:
        service.is_active = data["is_active"]

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return problem(
            422,
            "Invalid service change.",
            {"name": "A service with this name already exists."},
        )

    return service_json(service)


@api.delete("/tickets/<int:ticket_id>")
def delete_ticket(ticket_id):
    db.session.delete(db.get_or_404(Ticket, ticket_id))
    db.session.commit()
    return "", 204


@api.post("/services/<int:service_id>/call-next")
def api_call_next(service_id):
    db.get_or_404(Service, service_id)
    serving = db.session.scalar(db.select(Ticket).filter_by(status="called"))
    if serving is not None:
        return problem(409, "A ticket is already being served.")

    ticket = call_next(service_id)
    if ticket is None:
        return problem(409, "No one is waiting for this service.")
    return ticket_json(ticket)
