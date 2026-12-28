"""Base classes for the data that goes in and out of the API.

Never return a database model from a route, and never build one directly from a request. A response
schema lists exactly what its reader may see, so passengers and operators need different ones.
"""

from pydantic import BaseModel, ConfigDict


class RequestSchema(BaseModel):
    """Data from the browser. Unknown fields are an error, so nobody can set extra ones."""

    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


class ResponseSchema(BaseModel):
    """Data for the browser. Can be filled from a model with ``model_validate(row)``."""

    model_config = ConfigDict(from_attributes=True, frozen=True, hide_input_in_errors=True)
