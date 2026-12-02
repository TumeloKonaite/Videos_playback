from pydantic import BaseModel


class ProcessResponse(BaseModel):
    upload_id: str
    status: str
    bucket: str
    prefix: str
    master_key: str
