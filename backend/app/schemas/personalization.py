from typing import Literal

from pydantic import Field

from app.schemas.common import StrictModel


class PreferenceSettings(StrictModel):
    enabled: bool = True
    preference: Literal['balanced', 'comfort', 'fastest', 'less_walking', 'less_transfer'] | None = None


class RouteSelectionRequest(StrictModel):
    selection_token: str = Field(min_length=20, max_length=20000)
