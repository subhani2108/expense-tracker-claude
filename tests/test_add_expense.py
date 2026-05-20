import pytest
from app import app, session
from database.db import get_db, init_db
from database.queries import insert_expense

import pytest
import os
from app import app
from database.db import get_db, init_db
from database.queries import insert_expense

@pytest.fixture
def client():
    # Use a separate database for testing
    original_db_path = "spendly.db"
    test_db_path = "test_spendly.db"

    import database.db
    database.db.DATABASE_PATH = test_db_path

    app.config['TESTING'] = True
    app.config['WTF_CSRF_ENABLED'] = False

    with app.test_client() as client:
        with app.app_context():
            init_db()
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                           ("Test User", "test@example.com", "hash"))
            user_id = cursor.lastrowid
            conn.commit()
            conn.close()

            with client.session_transaction() as sess:
                sess['user_id'] = user_id
        yield client

    # Cleanup
    if os.path.exists(test_db_path):
        os.remove(test_db_path)
    database.db.DATABASE_PATH = original_db_path

def test_add_expense_unauthenticated(client):
    with client.session_transaction() as sess:
        sess.clear()

    response = client.get('/expenses/add')
    assert response.status_code == 302
    assert response.location == '/login'

def test_add_expense_get_authenticated(client):
    response = client.get('/expenses/add')
    assert response.status_code == 200
    assert b'Add Expense' in response.data
    assert b'<select' in response.data

def test_add_expense_post_success(client):
    data = {
        'amount': '50.0',
        'category': 'Food',
        'date': '2026-05-17',
        'description': 'Lunch'
    }
    response = client.post('/expenses/add', data=data, follow_redirects=True)
    assert response.status_code == 200 # redirected to profile

    with app.app_context():
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM expenses WHERE description = ?", ('Lunch',))
        row = cursor.fetchone()
        conn.close()
        assert row is not None
        assert row['amount'] == 50.0

def test_add_expense_post_invalid_amount(client):
    data = {
        'amount': '-10.0',
        'category': 'Food',
        'date': '2026-05-17',
        'description': 'Lunch'
    }
    response = client.post('/expenses/add', data=data)
    assert response.status_code == 200
    assert b'Please enter a valid positive amount' in response.data

def test_add_expense_post_invalid_category(client):
    data = {
        'amount': '50.0',
        'category': 'InvalidCat',
        'date': '2026-05-17',
        'description': 'Lunch'
    }
    response = client.post('/expenses/add', data=data)
    assert response.status_code == 200
    assert b'Please select a valid category' in response.data

def test_add_expense_post_invalid_date(client):
    data = {
        'amount': '50.0',
        'category': 'Food',
        'date': 'invalid-date',
        'description': 'Lunch'
    }
    response = client.post('/expenses/add', data=data)
    assert response.status_code == 200
    assert b'Invalid date format' in response.data

def test_add_expense_post_no_description(client):
    data = {
        'amount': '50.0',
        'category': 'Food',
        'date': '2026-05-17',
        'description': ''
    }
    response = client.post('/expenses/add', data=data, follow_redirects=True)
    assert response.status_code == 200

    with app.app_context():
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT description FROM expenses WHERE amount = 50.0 AND description IS NULL")
        row = cursor.fetchone()
        conn.close()
        assert row is not None
