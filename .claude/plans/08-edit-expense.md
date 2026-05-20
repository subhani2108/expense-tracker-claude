# Implementation Plan: Edit Expense Feature (Step 08)

## Context
The "Edit Expense" feature allows logged-in users to modify their existing expenses. This is essential for correcting entry errors in amount, category, date, or description. The implementation must ensure strict ownership: users can only view or edit expenses they created.

## Recommended Approach

### 1. Database Layer (`database/queries.py`)
- **Update `get_recent_transactions`**: Modify the `SELECT` statement to include the `id` column from the `expenses` table and update the list comprehension to include `id` in the returned dictionaries.
- **Implement `get_expense_by_id(expense_id, user_id)`**:
  - Use a parameterized query: `SELECT id, amount, category, date, description FROM expenses WHERE id = ? AND user_id = ?`.
  - Return the row as a dictionary if found, otherwise return `None`.
- **Implement `update_expense(expense_id, user_id, amount, category, date, description)`**:
  - Use a parameterized `UPDATE` query: `UPDATE expenses SET amount = ?, category = ?, date = ?, description = ? WHERE id = ? AND user_id = ?`.
  - Call `conn.commit()` to persist changes.

### 2. Application Routes (`app.py`)
- **Update Route Decorator**: Change `/expenses/<int:id>/edit` to allow both `GET` and `POST` methods.
- **GET Handler**:
  - Verify authentication (`session.get("user_id")`). Redirect to `/login` if missing.
  - Call `get_expense_by_id(id, session["user_id"])`.
  - Return `abort(404)` if the expense is not found or not owned.
  - Render `edit_expense.html` passing the `expense` object and `EXPENSE_CATEGORIES`.
- **POST Handler**:
  - Verify authentication.
  - Retrieve form data: `amount`, `category`, `date`, `description`.
  - **Validation** (Replicating `add_expense` logic):
    - Amount: Must be a positive `float` > 0.
    - Category: Must be in `EXPENSE_CATEGORIES`.
    - Date: Must be a valid `YYYY-MM-DD` string.
    - Description: Strip whitespace; set to `None` if blank.
  - If validation fails: Flash the error and re-render `edit_expense.html` with the *submitted* values.
  - If validation succeeds: Call `update_expense(...)` and redirect to `url_for("profile")` with a success message.

### 3. Frontend Implementation
- **Modify `templates/profile.html`**:
  - Add an "Actions" column to the transactions table.
  - Add an "Edit" link to each row: `<a href="/expenses/{{ tx.id }}/edit">Edit</a>`.
- **Create `templates/edit_expense.html`**:
  - Extend `base.html`.
  - Implement a form that mirrors `add_expense.html` but pre-populated with the existing expense values.
  - Use `<form method="POST" action="/expenses/{{ expense.id }}/edit">`.
  - Ensure the category `<select>` pre-selects the current category.
  - Include a "Cancel" link back to the profile page.

## Critical Files
- `database/queries.py`
- `app.py`
- `templates/profile.html`
- `templates/edit_expense.html`

## Reused Utilities
- `get_db()` in `database/db.py` for database connections.
- `EXPENSE_CATEGORIES` in `app.py` for category validation and dropdowns.
- `flash()` and `redirect()` for user feedback and navigation.

## Verification Plan
- **Authentication**: Verify that accessing the edit route while logged out redirects to `/login`.
- **Ownership**: 
  - Verify that editing an expense owned by the current user works (200 OK).
  - Verify that editing an expense owned by another user returns 404.
  - Verify that a non-existent ID returns 404.
- **Validation**: 
  - Test invalid amounts (negative, zero, non-numeric).
  - Test invalid categories and date formats.
  - Verify that the form retains submitted values upon validation failure.
- **Successful Edit**:
  - Change amount and category, then save.
  - Verify that the profile page reflects the changes.
  - Verify that the description can be cleared (saved as `NULL` in DB).
- **UI**: Verify the "Edit" link appears for every transaction in the profile list.
