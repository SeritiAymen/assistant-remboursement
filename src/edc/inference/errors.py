class InferenceError(Exception):
    pass


class ProviderUnavailableError(InferenceError):
    pass


class TemporaryError(InferenceError):
    pass


class InvalidOutputError(InferenceError):
    pass
