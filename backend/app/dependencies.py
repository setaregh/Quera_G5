"""What a route can ask for in its parameters.

``main.py`` opens these once per process and hands them over with ``provide``.
"""

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.background import BackgroundWork
from app.core.config import WebSettings
from app.db.engine import Database
from app.modules.auth.limits import LoginLimiter
from app.modules.chat.model import ChatModel, MockModel
from app.modules.summaries.model import MockSummaryModel


@dataclass(frozen=True)
class Resources:
    settings: WebSettings
    database: Database
    background: BackgroundWork
    model: ChatModel = field(default_factory=MockModel)
    summary_model: ChatModel = field(default_factory=MockSummaryModel)
    login_limiter: LoginLimiter = field(default_factory=LoginLimiter)


def provide(app: FastAPI, resources: Resources) -> None:
    app.state.resources = resources


def get_resources(request: Request) -> Resources:
    resources: Resources = request.app.state.resources
    return resources


ResourcesDep = Annotated[Resources, Depends(get_resources)]


def get_settings(resources: ResourcesDep) -> WebSettings:
    return resources.settings


def get_database(resources: ResourcesDep) -> Database:
    return resources.database


def get_background(resources: ResourcesDep) -> BackgroundWork:
    return resources.background


def get_model(resources: ResourcesDep) -> ChatModel:
    return resources.model


def get_summary_model(resources: ResourcesDep) -> ChatModel:
    return resources.summary_model


async def get_session(resources: ResourcesDep) -> AsyncIterator[AsyncSession]:
    async with resources.database.request_sessions() as session:
        yield session


SettingsDep = Annotated[WebSettings, Depends(get_settings)]
BackgroundDep = Annotated[BackgroundWork, Depends(get_background)]
ModelDep = Annotated[ChatModel, Depends(get_model)]
SummaryModelDep = Annotated[ChatModel, Depends(get_summary_model)]

# For normal routes. A route that streams must ask for DatabaseDep instead and open short sessions,
# because this one stays open until the whole answer is sent.
SessionDep = Annotated[AsyncSession, Depends(get_session)]
DatabaseDep = Annotated[Database, Depends(get_database)]
