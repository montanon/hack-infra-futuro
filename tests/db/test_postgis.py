from sqlalchemy import func, select
from sqlalchemy.orm import Session


def test_postgis_is_installed(session: Session) -> None:
    version = session.scalar(select(func.postgis_version()))
    assert isinstance(version, str)
    assert version
