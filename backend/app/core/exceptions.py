class VexoraError(Exception):
    status_code = 500

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class FileValidationError(VexoraError):
    status_code = 422


class ExtractionError(VexoraError):
    status_code = 422


class NotFoundError(VexoraError):
    status_code = 404


class ForbiddenError(VexoraError):
    status_code = 403


class ConflictError(VexoraError):
    status_code = 409


class EmbeddingError(VexoraError):
    status_code = 500


class MemoryGuardError(VexoraError):
    status_code = 507
