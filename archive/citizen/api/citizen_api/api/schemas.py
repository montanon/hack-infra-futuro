"""Request and response models. These shape the OpenAPI schema the frontend types are generated from."""

from pydantic import BaseModel


class Health(BaseModel):
    status: str
    database: str
