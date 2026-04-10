"""Service package."""

# Modules are imported lazily in tests to avoid initializing database engines.

__all__ = [
    "get_brand_service",
    "get_brand_Campaign_service",
    "get_brand_Campaign_chat_step_service",
    "get_chat_step_service",
    "get_form_response_service",
    "get_kol_service",
    "get_kol_line_service",
    "get_kol_campaign_service",
    "get_kol_process_service",
    "get_kol_order_service",
    "get_kol_video_service",
    "get_line_chat_log_service",
    "get_message_processor_service",
    "get_kol_data_updater",
    "get_kol_data_updater_direct",
    "get_shop_service",
    "get_creator_service",
    "get_product_service",
    "get_sample_request_service",
    "get_sample_request_status_history_service",
]

def __getattr__(name):
    if name in __all__:
        from importlib import import_module
        module_map = {
            "get_brand_service": "app.services.brand",
            "get_brand_Campaign_service": "app.services.brand",
            "get_brand_Campaign_chat_step_service": "app.services.brand",
            "get_chat_step_service": "app.services.brand",
            "get_form_response_service": "app.services.brand",
            "get_kol_service": "app.services.kol",
            "get_kol_line_service": "app.services.kol",
            "get_kol_campaign_service": "app.services.kol",
            "get_kol_process_service": "app.services.kol",
            "get_kol_order_service": "app.services.kol",
            "get_kol_video_service": "app.services.kol",
            "get_line_chat_log_service": "app.services.kol",
            "get_message_processor_service": "app.services.message_processor",
            "get_kol_data_updater": "app.services.kol_data_updater",
            "get_kol_data_updater_direct": "app.services.kol_data_updater",
            "get_shop_service": "app.services.tiktok_affiliate",
            "get_creator_service": "app.services.tiktok_affiliate",
            "get_product_service": "app.services.tiktok_affiliate",
            "get_sample_request_service": "app.services.tiktok_affiliate",
            "get_sample_request_status_history_service": "app.services.tiktok_affiliate",
        }
        module = import_module(module_map[name])
        return getattr(module, name)
    raise AttributeError(f"module 'app.services' has no attribute {name}")
