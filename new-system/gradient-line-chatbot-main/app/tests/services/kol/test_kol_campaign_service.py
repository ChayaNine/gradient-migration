from pytest import fixture
from app.services.kol import KolCampaignService
from app.core.database import get_session

@fixture
def service():
    return KolCampaignService(session=next(get_session()))

class TestKolCampaignService:
    def test_get_day_acceptance(self, service: KolCampaignService):
        result = service.get_day_acceptance(brand_id=3, start_date="2025-07-02", end_date="2025-07-13")
        print(result)
        assert result is not None
        