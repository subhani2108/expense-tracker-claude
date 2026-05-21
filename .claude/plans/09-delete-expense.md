# Implementation Plan: Delete Expense

## Context
The "Delete Expense" feature allows authenticated users to permanently remove their own expense records from the system. This is a critical part of the CRUD operations for expense management, allowing users to correct mistakes or remove outdated entries. The implementation focuses on security (ownership verification) and user experience (confirmation dialog and clear feedback).

## Recommended Approach

### 1. Database Layer (`database/queries.py`)
- Add a new helper function `delete_expense(expense_id, user_id)`.
- Implementation:
    - Use `with get_db() as conn:` to manage the connection.
    - Execute a parameterized query: `DELETE FROM expenses WHERE id = ? AND user_id = ?`.
    - This query ensures that a user can only delete an expense if it belongs to them.
    - Call `conn.commit()` to persist the change.

### 2. Backend Routes (`app.py`)
- Modify the existing placeholder route `/expenses/<int:id>/delete`.
- Change the decorator to accept only `POST` requests: `@app.route("/expenses/<int:id>/delete", methods=["POST"])`.
- Logic flow:
    1. **Authentication**: Check if `user_id` exists in the session. If not, redirect to `/login`.
    2. **Ownership Verification**: Call `get_expense_by_id(id, session["user_id"])`. If it returns `None`, call `abort(404)` because the expense either doesn't exist or belongs to another user.
    3. **Deletion**: Call `delete_expense(id, session["user_id"])`.
    4. **Feedback**: Flash a success message: `"Expense deleted successfully!"`.
    5. **Redirect**: Return `redirect(url_for("profile"))`.

### 3. User Interface (`templates/profile.html`)
- Locate the transaction row inside the `{% for tx in transactions %}` loop.
- Add a delete form immediately after the "Edit" link:
    ```html
    <form method="POST" action="/expenses/{{ tx.id }}/delete" style="display:inline"
          onsubmit="return confirm('Delete this expense?')">
        <button type="submit" class="btn-delete">Delete</button>
    </form>
    ```
- The `onsubmit` handler provides a simple browser-native confirmation dialog to prevent accidental deletions.

### 4. Styling (`static/css/style.css`)
- Add a `.btn-delete` class to style the deletion button.
- Use existing CSS variables for a consistent "danger" look:
    - `background-color: var(--danger);`
    - `color: var(--paper);`
    - `border-radius: var(--radius-sm);`
    - `font-size: 0.8rem;`
    - `padding: 0.2rem 0.5rem;`
    - `cursor: pointer;`
    - `border: none;`

## Verification Plan
- **Authentication**: Try to POST to the delete route while logged out $\rightarrow$ Expect redirect to `/login`.
- **Ownership Guard**: Try to POST to the delete route with an ID of an expense belonging to another user $\rightarrow$ Expect 404 Not Found.
- **Invalid ID**: Try to POST to the delete route with a non-existent ID $\rightarrow$ Expect 404 Not Found.
- **Method Guard**: Try to GET the delete route $\rightarrow$ Expect 405 Method Not Allowed.
- **Successful Deletion**:
    - Click "Delete" on an expense in the profile page.
    - Confirm the browser dialog.
    - Verify the expense is removed from the list and a success message is shown.
- **Cancellation**:
    - Click "Delete" on an expense.
    - Cancel the browser dialog.
    - Verify the expense remains in the list.
