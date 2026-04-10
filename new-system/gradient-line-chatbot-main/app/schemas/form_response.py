from pydantic import BaseModel
from typing import Optional, List, Tuple, Dict, Any

class FormResponseWithoutResponse(BaseModel):
    id: int
    brand_id: int
    name: str
    is_active: bool
    url: Optional[str]
    key_message: Optional[str]
    details: Optional[str]
    form_id: Optional[str]
    columns: Optional[List[str]]
    columns_for_send: Optional[List[Tuple[str, str]]]
    parcel_check_column: Optional[str]
    parcel_check_contain: Optional[str]
    custom_check_column: Optional[str]
    custom_check_contain: Optional[str]
    custom_2_check_column: Optional[str]
    custom_2_check_contain: Optional[str]
    tracking_no_column: Optional[str]
    check_to_step: Optional[Dict[str, Any]]
    to_chat_step_id: Optional[int]

    class Config:
        orm_mode = True