from sqlalchemy.orm import Session

from typing import Callable, Type, Any
from fastapi import Depends
from sqlmodel import Session

from .database import get_session, get_session_affiliated
from app.core.service_factory import ServiceFactory

def provide_services(*service_classes: Type[Any]) -> Callable[[Session], Any]:
    """Create a FastAPI dependency that instantiates the given service classes
    with a shared database session.
    Returns a single service instance for one class or a tuple for many."""

    def _provider(session: Session = Depends(get_session)) -> Any:
        instances = [cls(session) for cls in service_classes]
        if len(instances) == 1:
            return instances[0]
        return tuple(instances)

    return _provider


def get_service_factory(session = Depends(get_session), aff_session = Depends(get_session_affiliated)) -> ServiceFactory:
    return ServiceFactory(session, aff_session)

def get_service_factory_direct() -> ServiceFactory:
    session = next(get_session())
    aff_session = next(get_session_affiliated())
    return ServiceFactory(session=session, aff_session=aff_session)
