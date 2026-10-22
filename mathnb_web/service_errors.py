class Conflict(ValueError):
    """A stale client cannot safely merge its edits into current authority."""
