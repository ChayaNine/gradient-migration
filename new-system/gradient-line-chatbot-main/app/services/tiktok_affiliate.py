import requests
from fastapi import Depends
from sqlmodel import Session, select
from dataclasses import dataclass

from app.services.base import BaseService
from app.models.tiktok_affiliate.models import (
    Shop,
    Creator,
    Product,
    SampleRequest,
    SampleRequestStatusHistory,
)
from app.core.database import get_session_affiliated
from app.config import Config
from app.core.database import get_session


class ShopService(BaseService):
    def __init__(self, session: Session):
        super().__init__(Shop, session)


class CreatorService(BaseService):
    def __init__(self, session: Session):
        super().__init__(Creator, session)

    def get_creator_id_by_tiktok_account(self, tiktok_account: str) -> str:
        """
        Get the creator ID by TikTok account.
        """
        creator = self.session.exec(
            select(Creator).where(Creator.name == tiktok_account)
        ).first()

        return (
            creator.tiktok_creator_id if creator and creator.tiktok_creator_id
            else None
        )


class ProductService(BaseService):
    def __init__(self, session: Session):
        super().__init__(Product, session)

    def get_by_tiktok_product_id(self, tiktok_product_id: str) -> Product:
        """
        Get a product by its TikTok product ID.
        """
        product = self.session.exec(
            select(Product).where(Product.tiktok_product_id == tiktok_product_id)
        ).first()

        return product


class SampleRequestService(BaseService):
    def __init__(self, session: Session):
        super().__init__(SampleRequest, session)


class SampleRequestStatusHistoryService(BaseService):
    def __init__(self, session: Session):
        super().__init__(SampleRequestStatusHistory, session)


class TikTokAffiliateAPI:
    def __init__(self):
        self.base_url = Config.TIKTOK_AFFILIATE_MICRO_SERVICE_URL
        self.api_key = Config.TIKTOK_AFFILIATE_MICRO_SERVICE_KEY

    def extract_request_data(self, data):
        status = data["status"]
        product_details = data["product"]

        product_output = {
            "id": product_details["id"],
            "name": product_details["title"],
            "product_link": product_details["sku_description"]
        }

        return {
            "status": status,
            "product_details": product_output,
            "created_at": data["created_at"],
        }

    def get_creator_request_status(
        self, shop_id, creator_id, page: int = 1, page_size: int = 10
    ):
        url = f"{self.base_url}/shop/{shop_id}/sample-request"
        headers = {"X-API-Key": f"{self.api_key}"}
        params = {"tiktok_creator_id": creator_id, "page": page, "page_size": page_size}
        response = requests.get(url, headers=headers, params=params)
        json_response = response.json()

        if json_response["items"]:
            responses = [self.extract_request_data(item) for item in json_response["items"]]
            return responses
        else:
            return None


# Dependency providers

def get_shop_service(session: Session = Depends(get_session_affiliated)) -> ShopService:
    return ShopService(session)


def get_creator_service(session: Session = Depends(get_session_affiliated)) -> CreatorService:
    return CreatorService(session)

def get_creator_service_direct() -> CreatorService:
    session = next(get_session_affiliated())
    return CreatorService(session=session)


def get_product_service(session: Session = Depends(get_session_affiliated)) -> ProductService:
    return ProductService(session)

def get_product_service_direct() -> ProductService:
    session = next(get_session_affiliated())
    return ProductService(session=session)


def get_sample_request_service(session: Session = Depends(get_session_affiliated)) -> SampleRequestService:
    return SampleRequestService(session)


def get_sample_request_status_history_service(
    session: Session = Depends(get_session_affiliated),
) -> SampleRequestStatusHistoryService:
    return SampleRequestStatusHistoryService(session)


@dataclass
class TikTokAffiliateServices:
    shop_service: ShopService = Depends(get_shop_service)
    creator_service: CreatorService = Depends(get_creator_service)
    product_service: ProductService = Depends(get_product_service)
    sample_request_service: SampleRequestService = Depends(get_sample_request_service)
    sample_request_status_history_service: SampleRequestStatusHistoryService = Depends(
        get_sample_request_status_history_service
    )


def get_tiktok_affiliate_services(
    session: Session = Depends(get_session_affiliated),
) -> TikTokAffiliateServices:
    return TikTokAffiliateServices(
        shop_service=get_shop_service(session),
        creator_service=get_creator_service(session),
        product_service=get_product_service(session),
        sample_request_service=get_sample_request_service(session),
        sample_request_status_history_service=get_sample_request_status_history_service(session),
    )