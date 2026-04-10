from dataclasses import dataclass
from app.services.kol_data_updater import KolDataUpdater


@dataclass
class DummyService:
    def create(self, *args, **kwargs):
        return kwargs.get("return_obj", {})

    def update(self, *args, **kwargs):
        return kwargs.get("return_obj", {})


@dataclass
class DummyKolServices:
    kol_order: DummyService
    kol_video: DummyService
    kol_campaign: DummyService
    kol_process: DummyService
    kol: DummyService


@dataclass
class DummyBrandServices:
    brand_campaign: DummyService


def make_services():
    service = DummyService()
    ks = DummyKolServices(
        kol_order=service,
        kol_video=service,
        kol_campaign=service,
        kol_process=service,
        kol=service,
    )
    bs = DummyBrandServices(brand_campaign=service)
    return ks, bs


def test_kol_data_updater_init():
    ks, bs = make_services()
    updater = KolDataUpdater(kol_services=ks, brand_services=bs)
    assert updater.kol_services is ks
    assert updater.brand_services is bs
