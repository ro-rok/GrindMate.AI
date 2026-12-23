"""The fixed list of security questions and how answers are stored."""
from ..core.security import hash_secret, verify_secret

SECURITY_QUESTIONS = [
    {"id": i, "question": q}
    for i, q in enumerate([
        "What city were you born in?",
        "What was the name of your first pet?",
        "What was your mother's maiden name?",
        "What was the name of your elementary school?",
        "What was your childhood nickname?",
        "What street did you grow up on?",
        "What was the make of your first car?",
        "What is your favorite movie?",
        "What was your favorite food as a child?",
        "What is the name of your best friend from childhood?",
    ], start=1)
]


def get_security_questions():
    return SECURITY_QUESTIONS


def get_security_question_by_id(question_id: int | None):
    return next((q for q in SECURITY_QUESTIONS if q["id"] == question_id), None)


def hash_security_answer(answer: str) -> str:
    return hash_secret(answer)


def verify_security_answer(plain_answer: str, hashed_answer: str) -> bool:
    return verify_secret(plain_answer, hashed_answer)
