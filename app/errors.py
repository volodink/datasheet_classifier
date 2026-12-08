class DatasheetError(Exception):
    """Base class for expected application errors."""


class FileTooLargeError(DatasheetError):
    pass


class DocumentExtractionError(DatasheetError):
    pass


class EmptyDocumentError(DatasheetError):
    pass


class AnalysisError(DatasheetError):
    pass


class AnalysisNotConfiguredError(DatasheetError):
    pass
