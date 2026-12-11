"""Application errors. Each carries an HTTP status and a message that is safe to show users."""


class AppError(Exception):
    status_code = 400
    default_message = "The request could not be completed."

    def __init__(self, message: str | None = None):
        self.message = message or self.default_message
        super().__init__(self.message)


class NotFoundError(AppError):
    status_code = 404
    default_message = "Not found."


class ConflictError(AppError):
    status_code = 409


class AuthError(AppError):
    status_code = 401
    default_message = "Please sign in."


class ForbiddenError(AppError):
    status_code = 403


class RateLimitError(AppError):
    status_code = 429
    default_message = "Too many requests. Please wait a minute and try again."


class PayloadTooLargeError(AppError):
    status_code = 413
    default_message = "The file is too large."


class LLMNotConfiguredError(AppError):
    status_code = 503
    default_message = "Gemini is not configured. Add GEMINI_API_KEY to backend/.env and restart the server."


class LLMError(AppError):
    status_code = 502
    default_message = "The AI service failed. Please try again."


class EmbeddingError(AppError):
    status_code = 503
    default_message = "The embedding model could not be used. Check the server log."


# PDF problems -------------------------------------------------------------
class PDFError(AppError):
    status_code = 422


class PDFNotFoundError(PDFError):
    status_code = 404


class InvalidPDFError(PDFError):
    default_message = "This is not a readable PDF (it may be corrupted)."


class EncryptedPDFError(PDFError):
    default_message = "This PDF is password protected. Remove the password and upload it again."


class EmptyPDFError(PDFError):
    default_message = "This PDF has no pages."
