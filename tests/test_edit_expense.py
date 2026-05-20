import pytest
from database.db import get_db, init_db
from app import app as flask_app, EXPENSE_CATEGORIES
from werkzeug.security import generate_password_hash

@pytest.fixture
def app():
    flask_app.config.update({
        'TESTING': True,
        'DATABASE': 'test_spendly.db',
        'SECRET_KEY': 'test-secret',
        'WTF_CSRF_ENABLED': False,
    })
    import os
    if os.path.exists('test_spendly.db'):
        os.remove('test_spendly.db')
    with flask_app.app_context():
        init_db()
        yield flask_app

@pytest.fixture
def client(app):
    return app.test_client()

@pytest.fixture
def auth_client(client, test_data):
    """A test client that is already logged in as 'testuser'."""
    client.post('/login', data={'email': 'testuser@example.com', 'password': 'testpass'})
    return client

@pytest.fixture
def test_data(app):
    """
    Sets up specific expenses:
    - One owned by the authenticated user (testuser)
    - One owned by a different user
    """
    with app.app_context():
        conn = get_db()
        cursor = conn.cursor()

        # Create primary test user
        cursor.execute("INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                     ("testuser", "testuser@example.com", generate_password_hash("testpass")))
        auth_user_id = cursor.lastrowid

        # Create another user
        cursor.execute("INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                     ("Other User", "other@example.com", generate_password_hash("otherpass")))
        other_user_id = cursor.lastrowid

        # Expense owned by auth user
        cursor.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
            (auth_user_id, 50.0, "Food", "2026-05-01", "Original Lunch")
        )
        auth_exp_id = cursor.lastrowid

        # Expense owned by other user
        cursor.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
            (other_user_id, 100.0, "Transport", "2026-05-01", "Other's Taxi")
        )
        other_exp_id = cursor.lastrowid

        conn.commit()
        conn.close()
        return {
            "auth_exp_id": auth_exp_id,
            "other_exp_id": other_exp_id
        }

class TestEditExpense:

    # --- Auth Guards ---

    def test_edit_expense_get_unauthenticated(self, client, test_data):
        response = client.get(f'/expenses/{test_data["auth_exp_id"]}/edit')
        assert response.status_code == 302
        assert response.location == '/login'

    def test_edit_expense_post_unauthenticated(self, client, test_data):
        response = client.post(f'/expenses/{test_data["auth_exp_id"]}/edit', data={})
        assert response.status_code == 302
        assert response.location == '/login'

    # --- Ownership & Permissions ---

    def test_edit_expense_get_success(self, auth_client, test_data):
        response = auth_client.get(f'/expenses/{test_data["auth_exp_id"]}/edit')
        assert response.status_code == 200
        # Verify pre-filled values in HTML
        html = response.data.decode()
        assert '50' in html # amount
        assert 'Food' in html # category
        assert '2026-05-01' in html # date
        assert 'Original Lunch' in html # description

    def test_edit_expense_get_not_found(self, auth_client):
        response = auth_client.get('/expenses/9999/edit')
        assert response.status_code == 404

    def test_edit_expense_get_wrong_owner(self, auth_client, test_data):
        response = auth_client.get(f'/expenses/{test_data["other_exp_id"]}/edit')
        assert response.status_code == 404

    def test_edit_expense_post_wrong_owner(self, auth_client, test_data):
        data = {
            'amount': '75.0',
            'category': 'Food',
            'date': '2026-05-01',
            'description': 'Sneaky Edit'
        }
        response = auth_client.post(f'/expenses/{test_data["other_exp_id"]}/edit', data=data)
        assert response.status_code == 404

    # --- Happy Path ---

    def test_edit_expense_post_success(self, app, auth_client, test_data):
        updated_data = {
            'amount': '75.50',
            'category': 'Shopping',
            'date': '2026-05-02',
            'description': 'Updated Expense'
        }
        response = auth_client.post(f'/expenses/{test_data["auth_exp_id"]}/edit', data=updated_data)

        assert response.status_code == 302
        # Check redirect to profile (via url_for)
        assert '/profile' in response.location

        # Verify DB update
        with app.app_context():
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("SELECT amount, category, date, description FROM expenses WHERE id = ?",
                         (test_data["auth_exp_id"],))
            row = cursor.fetchone()
            conn.close()
            assert row['amount'] == 75.50
            assert row['category'] == 'Shopping'
            assert row['date'] == '2026-05-02'
            assert row['description'] == 'Updated Expense'

    def test_edit_expense_post_empty_description(self, app, auth_client, test_data):
        updated_data = {
            'amount': '10.0',
            'category': 'Food',
            'date': '2026-05-01',
            'description': '' # Empty description
        }
        response = auth_client.post(f'/expenses/{test_data["auth_exp_id"]}/edit', data=updated_data)
        assert response.status_code == 302

        with app.app_context():
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("SELECT description FROM expenses WHERE id = ?", (test_data["auth_exp_id"],))
            row = cursor.fetchone()
            assert row['description'] is None

    # --- Validation Errors ---

    def test_edit_expense_post_invalid_amount_missing(self, auth_client, test_data):
        # Missing amount (empty string)
        data = {
            'amount': '',
            'category': 'Food',
            'date': '2026-05-01',
            'description': 'Test'
        }
        response = auth_client.post(f'/expenses/{test_data["auth_exp_id"]}/edit', data=data)
        assert response.status_code == 200
        assert b'Please enter a valid positive amount.' in response.data
        # Verify values are retained
        assert b'Food' in response.data
        assert b'Test' in response.data

    def test_edit_expense_post_invalid_amount_zero(self, auth_client, test_data):
        data = {
            'amount': '0',
            'category': 'Food',
            'date': '2026-05-01',
            'description': 'Test'
        }
        response = auth_client.post(f'/expenses/{test_data["auth_exp_id"]}/edit', data=data)
        assert response.status_code == 200
        assert b'Please enter a valid positive amount.' in response.data

    def test_edit_expense_post_invalid_amount_non_numeric(self, auth_client, test_data):
        data = {
            'amount': 'abc',
            'category': 'Food',
            'date': '2026-05-01',
            'description': 'Test'
        }
        response = auth_client.post(f'/expenses/{test_data["auth_exp_id"]}/edit', data=data)
        assert response.status_code == 200
        assert b'Please enter a valid positive amount.' in response.data

    def test_edit_expense_post_invalid_category(self, auth_client, test_data):
        data = {
            'amount': '10.0',
            'category': 'InvalidCat',
            'date': '2026-05-01',
            'description': 'Test'
        }
        response = auth_client.post(f'/expenses/{test_data["auth_exp_id"]}/edit', data=data)
        assert response.status_code == 200
        assert b'Please select a valid category.' in response.data

    def test_edit_expense_post_invalid_date(self, auth_client, test_data):
        data = {
            'amount': '10.0',
            'category': 'Food',
            'date': 'not-a-date',
            'description': 'Test'
        }
        response = auth_client.post(f'/expenses/{test_data["auth_exp_id"]}/edit', data=data)
        assert response.status_code == 200
        assert b'Invalid date format.' in response.data
