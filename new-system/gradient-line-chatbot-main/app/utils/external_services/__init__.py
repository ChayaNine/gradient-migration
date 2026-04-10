import os
from dataclasses import dataclass
from .firebase_services import FirebaseServices


@dataclass
class DummyFirebaseServices:
    """Fallback service used when Firebase is disabled."""

    def __getattr__(self, _):  # pragma: no cover - simple no-op proxy
        def _noop(*args, **kwargs):
            return None

        return _noop


def get_firebase_services() -> FirebaseServices:
    """Return a FirebaseServices instance or a dummy replacement."""
    if os.getenv("SKIP_FIREBASE"):
        return DummyFirebaseServices()  # type: ignore[return-value]
    return FirebaseServices()


fb = get_firebase_services()

__all__ = ["fb", "get_firebase_services", "FirebaseServices"]
