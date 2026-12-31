import uuid

from app.core.schemas import RequestSchema, ResponseSchema
from app.db.enums import CaseStatus


class OperatorRequest(RequestSchema):
    client_action_id: uuid.UUID


class OperatorRequestResponse(ResponseSchema):
    id: uuid.UUID
    tracking_code: str
    status: CaseStatus
