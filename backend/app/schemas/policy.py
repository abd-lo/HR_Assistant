import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class PolicyCreateRequest(BaseModel):
    title: str
    content: str


class PolicyUpdateRequest(BaseModel):
    title: str
    content: str


class PolicyOut(BaseModel):
    id: uuid.UUID
    title: str
    content: str
    uploaded_by: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
