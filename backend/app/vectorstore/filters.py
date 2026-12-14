from datetime import date

from app.metadata.models import date_to_int


def build_where(max_tier: int, departments: list[str] | None = None, date_from: date | None = None,
                date_to: date | None = None, file_types: list[str] | None = None,
                document_id: str | None = None) -> dict:
    """Chroma `where` clause. The access-tier ceiling is ALWAYS present."""
    conds: list[dict] = [{"access_tier": {"$lte": max_tier}}]
    if departments:
        conds.append({"department": departments[0]} if len(departments) == 1 else {"department": {"$in": departments}})
    if file_types:
        conds.append({"file_type": file_types[0]} if len(file_types) == 1 else {"file_type": {"$in": file_types}})
    if date_from:
        conds.append({"date_int": {"$gte": date_to_int(date_from)}})
    if date_to:
        conds.append({"date_int": {"$lte": date_to_int(date_to)}})
    if document_id:
        conds.append({"document_id": document_id})
    return conds[0] if len(conds) == 1 else {"$and": conds}
