from typing import Annotated
from uuid import UUID
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

class BookingWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_id: UUID
    case_id: Annotated[str, Field(min_length=1,max_length=100)]
    phone_e164: Annotated[str, Field(pattern=r"^\+[1-9][0-9]{7,14}$")]
    slot_iso: AwareDatetime
