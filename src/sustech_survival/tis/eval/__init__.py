"""TIS teaching evaluations.

The REST client was re-observed during the 2026 Fall window. Prefer
EvaluationClient for reads, editable questions and explicit draft-only saves.
Legacy browser helpers remain for compatibility and are not the native protocol.
"""

from .semester import Season, Semester
from .questions import QuestionType, Question, RatingQuestion, TextQuestion
from .evaluation import Evaluation
from .browser import TISAuthEval, auto_fill, lazy_submit

from .rest import EvaluationClient, EvaluationForm, EvaluationQuestion

__all__ = [
    "Season", "Semester", "QuestionType", "Question", "RatingQuestion", "TextQuestion",
    "Evaluation", "TISAuthEval", "auto_fill", "lazy_submit",
    "EvaluationClient", "EvaluationForm", "EvaluationQuestion",
]
