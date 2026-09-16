"""Usage ledger + export safety tests."""
from src.admin.usage import consume, release, reserve
from src.db import create_session, get_engine
from src.exports.safety import safe_cell
from src.models.base import Base


def _db():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return create_session()


def test_single_reservation_wins():
    db = _db()
    op1, created1 = reserve(db, user_id=1, meter="resume.generated", operation_key="op-1", units=1)
    op2, created2 = reserve(db, user_id=1, meter="resume.generated", operation_key="op-1", units=1)
    assert created1 is True
    assert created2 is False
    assert op1.id == op2.id
    assert consume(db, "op-1") is not None
    assert release(db, "op-1") is None  # already consumed
    db.close()


def test_export_formula_escaping():
    assert safe_cell("=HYPERLINK(\"x\")") == "'=HYPERLINK(\"x\")"
    assert safe_cell("+cmd") == "'+cmd"
    assert safe_cell("normal") == "normal"
