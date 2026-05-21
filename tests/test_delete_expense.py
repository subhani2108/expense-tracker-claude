import os
import uuid
import pytest
from database.db import get_db, init_db
from database.queries import delete_expense
from app import app as flask_app
from werkzeug.security import generate_password_hash

@pytest.fixture
def app():
    db_name = f"test_{uuid.uuid4()}.db"
    flask_app.config.update({
        'TESTING': True,
        'DATABASE': db_name,
        'SECRET_KEY': 'test-secret',
        'WTF_CSRF_ENABLED': False,
    })
    with flask_app.app_context():
        init_db()
        yield flask_app

    if os.path.exists(db_name):
        try:
            os.remove(db_name)
        except PermissionError:
            pass

@pytest.fixture
def client(app):
    return app.test_client()

@pytest.fixture
def test_data(app):
    """
    Sets up test users and expenses.
    Returns IDs needed for testing.
    """
    with app.app_context():
        conn = get_db()
        cursor = conn.cursor()

        # Primary test user
        cursor.execute("INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                     ("testuser", "testuser@example.com", generate_password_hash("testpass")))
        auth_user_id = cursor.lastrowid

        # Another user
        cursor.execute("INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                     ("Other User", "other@example.com", generate_password_hash("otherpass")))
        other_user_id = cursor.lastrowid

        # Expense owned by auth user
        cursor.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
            (auth_user_id, 50.0, "Food", "2026-05-01", "Lunch")
        )
        auth_exp_id = cursor.lastrowid

        # Expense owned by other user
        cursor.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
            (other_user_id, 100.0, "Transport", "2026-05-01", "Taxi")
        )
        other_exp_id = cursor.lastrowid

        conn.commit()
        conn.close()
        return {
            "auth_user_id": auth_user_id,
            "other_user_id": other_user_id,
            "auth_exp_id": auth_exp_id,
            "other_exp_id": other_exp_id
        }

@pytest.fixture
def auth_client(client, test_data):
    """A test client that is already logged in as 'testuser'."""
    client.post('/login', data={'email': 'testuser@example.com', 'password': 'testpass'})
    return client

class TestDeleteExpenseQuery:
    """Unit tests for the database helper function delete_expense."""

    def test_delete_expense_success(self, app, test_data):
        with app.app_context():
            delete_expense(test_data["auth_exp_id"], test_data["auth_user_id"])

            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM expenses WHERE id = ?", (test_data["auth_exp_id"],))
            row = cursor.fetchone()
            conn.close()
            assert row is None, "Expense should have been deleted from DB"

    def test_delete_expense_wrong_user(self, app, test_data):
        with app.app_context():
            # Attempt to delete auth_user's expense using other_user's ID
            delete_expense(test_data["auth_exp_id"], test_data["other_user_id"])

            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM expenses WHERE id = ?", (test_data["auth_exp_id"],))
            row = cursor.fetchone()
            conn.close()
            assert row is not None, "Expense should NOT be deleted if user_id is incorrect"

    def test_delete_expense_non_existent(self, app, test_data):
        with app.app_context():
            # Should not raise any error
            delete_expense(9999, test_data["auth_user_id"])

            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) as count FROM expenses")
            count = cursor.fetchone()["count"]
            conn.close()
            # Initial data had 2 expenses
            assert count == 2, "DB state should remain unchanged"

class TestDeleteExpenseRoute:
    """Integration tests for the POST /expenses/<int:id>/delete route."""

    def test_delete_expense_unauthenticated(self, client, test_data):
        response = client.post(f'/expenses/{test_data["auth_exp_id"]}/delete')
        assert response.status_code == 302
        assert response.location == '/login'

    def test_delete_expense_success(self, app, auth_client, test_data):
        response = auth_client.post(f'/expenses/{test_data["auth_exp_id"]}/delete')

        assert response.status_code == 302
        assert '/profile' in response.location

        # Verify DB side effect
        with app.app_context():
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM expenses WHERE id = ?", (test_data["auth_exp_id"],))
            row = cursor.fetchone()
            conn.close()
            assert row is None, "Expense should be removed from database after successful route call"

    def test_delete_expense_wrong_owner(self, auth_client, test_data):
        # Attempt to delete someone else's expense
        response = auth_client.post(f'/expenses/{test_data["other_exp_id"]}/delete')
        assert response.status_code == 404

    def test_delete_expense_not_found(self, auth_client):
        # Attempt to delete non-existent ID
        response = auth_client.post('/expenses/9999/delete')
        assert response.status_code == 404

    def test_delete_expense_method_not_allowed(self, auth_client, test_data):
        # GET should not be allowed for the delete action
        response = auth_client.get(f'/expenses/{test_data["auth_exp_id"]}/delete')
        assert response.status_code == 405
