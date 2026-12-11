import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db
from app.core.security import hash_password
from app.db.base import Base
from app.db.models import User
from app.main import app


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(engine)

    def override_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    with TestingSession() as db:
        db.add_all(
            [
                User(
                    username="admin",
                    full_name="School Admin",
                    role="admin",
                    password_hash=hash_password("test-password-123"),
                ),
                User(
                    username="math",
                    full_name="Math Teacher",
                    role="teacher",
                    password_hash=hash_password("test-password-123"),
                ),
                User(
                    username="class",
                    full_name="Class Teacher",
                    role="teacher",
                    password_hash=hash_password("test-password-123"),
                ),
            ]
        )
        db.commit()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def token(client):
    response = client.post(
        "/api/v1/auth/login", json={"username": "admin", "password": "test-password-123"}
    )
    return response.json()["access_token"]
