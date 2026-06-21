from enum import Enum


class CommentCategory(str, Enum):
    SUPPORT = "Support / Praise"
    CRITICISM = "Criticism"
    QUESTION = "Question"
    INFORMATION = "Information"
    HUMOR = "Humor / Sarcasm"
