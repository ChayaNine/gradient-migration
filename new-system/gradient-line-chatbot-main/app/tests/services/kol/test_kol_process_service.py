from pytest import fixture
from app.services.kol import KolProcessService
from app.core.database import get_session

@fixture
def service():
    return KolProcessService(session=next(get_session()))

class TestKolProcessService:
    def test_get_average_time_spent(self, service: KolProcessService):
        result = service.get_average_time_spent(brand_id=1, brand_campaign_id=7, start_date="2025-08-01", end_date="2025-08-31")
        print(result)
        assert result is not None
        