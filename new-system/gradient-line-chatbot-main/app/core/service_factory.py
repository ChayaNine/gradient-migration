from typing import Callable, Any
from fastapi import Depends
from sqlmodel import Session

from .database import get_session


from app.services.brand import BrandServices, get_brand_services
from app.services.kol import KolServices, get_kol_services
from app.services.tiktok_affiliate import ( TikTokAffiliateServices, get_tiktok_affiliate_services)


class ServiceFactory:
    def __init__(self, session: Session, aff_session: Session):
        self.session = session
        self.aff_session = aff_session

    def get_brand_services(self) -> BrandServices:
        return get_brand_services(self.session)

    def get_kol_services(self) -> KolServices:
        return get_kol_services(self.session)

    def get_tiktok_affiliate_services(self) -> TikTokAffiliateServices:
        return get_tiktok_affiliate_services( self.aff_session)
