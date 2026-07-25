class JobProcessingError(Exception):
    """Custom exception raised when any stage of the video pipeline fails."""
    def __init__(self, message: str):
        self.message = message
        super().__init__(self.message)
