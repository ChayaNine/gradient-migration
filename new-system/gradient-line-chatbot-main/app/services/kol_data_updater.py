from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from fastapi import Depends
from app.core.dependencies import (
    get_service_factory,
    get_service_factory_direct,
    ServiceFactory,
)

from app.models import Kol, KolLine, KolOrder, KolVideo, KolCampaign, KolProcess, BrandCampaign
from app.services.kol import KolServices
from app.services.brand import BrandServices


@dataclass
class KolDataUpdater:
    """Encapsulates logic for updating KOL related data."""

    kol_services: KolServices
    brand_services: BrandServices

    def handle_order_details(
        self,
        kol_line: KolLine,
        kol_campaign: KolCampaign,
        order_details: Dict,
        form_response_id=None,
    ) -> KolCampaign:
        """Create a KolOrder and attach it to the campaign."""
        kol_order_service = self.kol_services.kol_order
        kol_campaign_service = self.kol_services.kol_campaign

        kol_order = kol_order_service.create(
            KolOrder(
                kol_line_id=kol_line.id,
                brand_campaign_id=kol_campaign.brand_campaign.id,
                order_details=order_details,
                form_response_id=form_response_id,
            )
        )
        kol_campaign.kol_order_id = kol_order.id
        return kol_campaign_service.update(kol_campaign.id, kol_campaign)

    def handle_video_data(
        self,
        kol_line,
        kol_campaign: KolCampaign,
        video_data: Dict,
    ) -> KolCampaign:
        """Create a KolVideo and attach it to the campaign."""
        kol_video_service = self.kol_services.kol_video
        kol_campaign_service = self.kol_services.kol_campaign

        kol_video = kol_video_service.create(
            KolVideo(
                kol_line_id=kol_line.id,
                brand_campaign_id=kol_campaign.brand_campaign.id,
                video_link=video_data.get("video_link", None),
                gen_code=video_data.get("gen_code", None),
            )
        )
        kol_campaign.kol_video_id = kol_video.id
        return kol_campaign_service.update(kol_campaign.id, kol_campaign)

    def handle_new_campaign(
        self, kol_line: KolLine, result: Dict
    ) -> Tuple[Optional[KolProcess], Optional[KolCampaign]]:
        """Create a new campaign and process when activation code is detected."""
        brand_campaign_service = self.brand_services.brand_campaign
        kol_service = self.kol_services.kol
        kol_campaign_service = self.kol_services.kol_campaign
        kol_process_service = self.kol_services.kol_process

        brand_campaign_id = result.get("brand_campaign_id")
        brand_campaign: BrandCampaign = brand_campaign_service.get(brand_campaign_id)
        chat_step = brand_campaign_service.get_start_step(
            brand_campaign_id=brand_campaign_id
        )
        if not chat_step:
            return None, None

        kol: Kol = kol_line.kol

        if kol_line.brand_id != brand_campaign.brand_id:
            kol_line_service = self.kol_services.kol_line

            kol_line = kol_line_service.update_or_create_kol(
                brand_id=brand_campaign.brand_id,
                line_user_id=kol_line.line_user_id,
                display_name=kol.name,
                kol_type=kol.kol_type,
                picture_url=kol.picture_url,
            )

        kol.tiktok_account = result.get("tiktok_account", kol.tiktok_account)
        kol.kol_type = result.get("kol_type", kol.kol_type)
        kol_service.update(kol_line.kol.id, kol_line.kol)

        kol_campaign = kol_campaign_service.create(
            KolCampaign(
                kol_line_id=kol_line.id,
                brand_campaign_id=brand_campaign_id,
            )
        )
        kol_process = kol_process_service.create(
            KolProcess(
                kol_line_id=kol_line.id,
                kol_campaign_id=kol_campaign.id,
                chat_step_id=chat_step.id,
            )
        )
        return kol_process, kol_campaign, kol_line

    def handle_activate_code(
        self, kol_line: KolLine, result: Dict
    ) -> Tuple[Optional[KolProcess], Optional[KolCampaign]]:
        """Handle activation code and return new campaign and process."""
        kol_service = self.kol_services.kol

        kol: Kol = kol_line.kol
        kol.tiktok_account = result.get("tiktok_account", kol.tiktok_account)
        kol.kol_type = result.get("kol_type", kol.kol_type)
        kol_service.update(kol_line.kol.id, kol)
        return kol

    def handle_kol_details(
        self, kol: Kol, result: Dict
    ):
        """Update KOL details based on the result."""
        kol.tiktok_account = result.get("tiktok_account", kol.tiktok_account)
        kol.tiktok_creator_id = result.get("tiktok_creator_id", kol.tiktok_creator_id)
        kol.details = result.get("details", kol.details)
        return self.kol_services.kol.update(kol.id, kol)


def get_kol_data_updater(
    service_factory: ServiceFactory = Depends(get_service_factory),
) -> KolDataUpdater:
    kol_services = service_factory.get_kol_services()
    brand_services = service_factory.get_brand_services()
    return KolDataUpdater(kol_services=kol_services, brand_services=brand_services)


def get_kol_data_updater_direct() -> KolDataUpdater:
    factory = get_service_factory_direct()
    return KolDataUpdater(
        kol_services=factory.get_kol_services(),
        brand_services=factory.get_brand_services(),
    )