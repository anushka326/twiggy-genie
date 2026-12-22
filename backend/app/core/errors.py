class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, **details):
        self.status = status
        self.code = code
        self.message = message
        self.details = details


def unauthorized() -> ApiError:
    return ApiError(401, "UNAUTHORIZED", "Invalid credentials or expired token.")
