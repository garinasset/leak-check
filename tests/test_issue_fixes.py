import unittest

from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine

from db.crud import get_session
from main import app
from models.database import Base, Person, Source
from models.request import ModelRequestQuery


class IssueFixTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)

        def test_session():
            with Session(self.engine) as session:
                yield session

        app.dependency_overrides[get_session] = test_session
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.addCleanup(app.dependency_overrides.pop, get_session, None)
        self.addCleanup(self.engine.dispose)

    def test_email_with_hyphens_is_used_for_lookup(self):
        with Session(self.engine) as session:
            session.add(Source(id=1, source="email source"))
            session.add(Person(
                rowid=1, email="first-last@example-domain.com", source_id=1
            ))
            session.commit()

        response = self.client.post(
            "/dig/masking", json={"q": "  first-last@example-domain.com  "}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["source"], ["email source"])
        self.assertEqual(response.json()["email"], ["fi***@example-domain.com"])
        self.assertEqual(
            ModelRequestQuery(q="+86 (138) 0000-0001").q, "+8613800000001"
        )

    def test_zero_accounts_are_not_returned_or_used_for_association(self):
        with Session(self.engine) as session:
            session.add_all([
                Source(id=1, source="first source"),
                Source(id=2, source="second source"),
            ])
            session.add_all([
                Person(rowid=1, phone="13800000001", qq=0, weibo=0, source_id=1),
                Person(rowid=2, phone="13800000002", qq=0, source_id=2),
            ])
            session.commit()

        response = self.client.post("/dig/masking", json={"q": "13800000001"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["qq"], [])
        self.assertEqual(response.json()["weibo"], [])
        self.assertEqual(response.json()["source"], ["first source"])

    def test_nonzero_accounts_are_still_masked(self):
        with Session(self.engine) as session:
            session.add(Source(id=1, source="source"))
            session.add(Person(
                rowid=1, phone="13800000001", qq=123456, weibo=123456, source_id=1
            ))
            session.commit()

        response = self.client.post("/dig/masking", json={"q": "13800000001"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["qq"], ["***456"])
        self.assertEqual(response.json()["weibo"], ["***456"])

    def test_empty_count_and_existing_rowid_estimate(self):
        self.assertEqual(self.client.get("/counts").text, "0")

        with Session(self.engine) as session:
            session.add(Source(id=1, source="source"))
            session.add(Person(rowid=5, source_id=1))
            session.commit()

        self.assertEqual(self.client.get("/counts").text, "5")


if __name__ == "__main__":
    unittest.main()
