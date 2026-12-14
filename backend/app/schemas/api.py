from datetime import date

from pydantic import BaseModel, Field, model_validator


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=50)
    departments: list[str] | None = None
    file_types: list[str] | None = None
    date_from: date | None = None
    date_to: date | None = None
    max_tier: int | None = Field(default=None, ge=1, le=4, description="Optional LOWER ceiling; cannot exceed your clearance")

    @model_validator(mode="after")
    def _dates(self):
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("date_from must be on or before date_to")
        return self


class SearchHit(BaseModel):
    chunk_id: str
    text: str
    similarity: float
    document_id: str
    filename: str
    file_type: str
    department: str
    access_tier: int
    document_date: str
    page_number: int | None
    section: str | None
    chunk_index: int
    source: str


class SearchResponse(BaseModel):
    query: str
    effective_max_tier: int
    count: int
    results: list[SearchHit]


class UploadResult(BaseModel):
    filename: str
    status: str
    document_id: str | None = None
    message: str = ""


class UploadResponse(BaseModel):
    accepted: int
    duplicates: int
    rejected: int
    results: list[UploadResult]


class MetadataPatch(BaseModel):
    department: str | None = None
    access_tier: int | None = Field(default=None, ge=1, le=4)
    document_date: date | None = None


class BenchmarkRequest(BaseModel):
    batch_sizes: list[int] = Field(default=[10, 50, 100, 200])
    repeats: int = Field(default=3, ge=1, le=10)

    @model_validator(mode="after")
    def _sizes(self):
        if not self.batch_sizes or any(b < 1 or b > 500 for b in self.batch_sizes):
            raise ValueError("batch_sizes must be non-empty with values between 1 and 500")
        return self
