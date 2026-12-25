from datetime import datetime

import anthropic
from sqlalchemy.dialects.postgresql import insert

from database import SessionLocal
from db_models import CachedAnswer
from prices import get_prices_timeperiod, get_monthly_averages


class NoAnswerError(Exception):
    """Claude svarte, men uten et komplett svar som kan vises eller lagres."""


def ask_claude(question: str, region):
    client = anthropic.Anthropic()
    data = get_monthly_averages(region)
    message = client.messages.create(
        system=f"Her er strømprisdata fra databasen for region:{region}\n{data}",
        model="claude-sonnet-5-6",
        # Tenking teller med i max_tokens, så grensen må ha god margin over selve svaret.
        max_tokens=8000,
        output_config={"effort": "low"},
        messages=[{"role": "user", "content": question}]
    )
    # Svaret kan starte med tenkeblokker, så tekstblokkene må velges på type.
    answer = "".join(block.text for block in message.content if block.type == "text")
    if message.stop_reason != "end_turn" or not answer.strip():
        raise NoAnswerError(f"stop_reason={message.stop_reason}")
    return answer

def get_cached_answer(question: str, region: str):
    db = SessionLocal()
    result = db.query(CachedAnswer) \
        .filter(CachedAnswer.question == question) \
        .filter(CachedAnswer.region == region) \
        .all()
    db.close()
    if not result:
        return None
    else:
        return result[0].answer

def save_answer(question: str, answer: str, region: str):
    db = SessionLocal()
    stmt = insert(CachedAnswer).values(
            question=question,
            answer=answer,
            created_at = datetime.now(),
            region = region
        ).on_conflict_do_nothing()
    db.execute(stmt)
    db.commit()
    db.close()