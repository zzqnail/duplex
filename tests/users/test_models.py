import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from duplex.core.config import settings
from duplex.users.models import User


@pytest_asyncio.fixture
async def test_session():
    engine = create_async_engine(settings.database_url)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        yield session
        await session.rollback()  # Rollback any changes made during the test

    await engine.dispose()


@pytest.mark.asyncio
async def test_create_user(test_session):
    new_user = User(username="testuser", password_hash="hashedpassword")
    test_session.add(new_user)  # Add user to the database
    await test_session.flush()  # Flush to get the ID assigned
    test_session.expunge_all()

    result = await test_session.execute(
        select(User).where(User.username == new_user.username)
    )
    db_user = result.scalar_one()

    assert db_user.password_hash == new_user.password_hash
    assert db_user.created_at is not None


@pytest.mark.asyncio
async def test_create_repeat_user(test_session):
    new_user1 = User(username="testuser", password_hash="hashedpassword")
    new_user2 = User(username="testuser", password_hash="hashedpassword")
    test_session.add(new_user1)
    await test_session.flush()
    test_session.expunge_all()

    with pytest.raises(IntegrityError):
        test_session.add(new_user2)
        await test_session.flush()
