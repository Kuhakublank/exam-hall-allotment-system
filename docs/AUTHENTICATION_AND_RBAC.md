# Authentication & Role-Based Access Control (RBAC)

The system uses database-backed authentication (`Flask-Login` + `CSRFProtect`) with two strictly separated administrator roles stored in the `users` table.

---

## 1. Roles & Permissions

| Capability | Super Admin (`superadmin`) | Admin (`admin`) |
| :--- | :---: | :---: |
| Login / Logout & Dashboard | Yes (Super Admin Dashboard) | Yes (Admin Dashboard) |
| Student Management & CSV/XLSX Import | Yes | Yes |
| Hall & Seat Management | Yes | Yes |
| Subject, Exam & Allocation Management | Yes | Yes |
| View Reports | Yes | Yes |
| User / Admin Account Management (`/admin/users/`) | Yes | **No (`403 Forbidden`)** |
| View Audit Logs (`/admin/audit-logs/`) | Yes | **No (`403 Forbidden`)** |
| System Settings (`/settings`) | Yes | **No (`403 Forbidden`)** |

---

## 2. Security Safeguards

- **Database Role Constraint:** `users.role` enforces `CHECK (role IN ('superadmin', 'admin'))` plus SQLAlchemy `@validates("role")`.
- **Backend Route Protection:** Every protected route validates permissions server-side using `@admin_required` (`superadmin` or `admin`) or `@superadmin_required` (`superadmin` only). Hiding sidebar links alone is never relied upon.
- **Privilege Escalation Prevention:**
  - The Admin Management form (`CreateAdminForm`) has no role selector and always creates `role='admin'`.
  - Editing an administrator (`EditAdminForm`) cannot change `role`.
  - Admins cannot access `/admin/users/*`, `/admin/audit-logs/`, or `/settings` even via direct URL or manipulated POST requests.
- **Super Admin Safeguards:**
  - Initial Super Admin creation (`create-superadmin`) is blocked once a Super Admin already exists.
  - A logged-in Super Admin cannot deactivate or delete their own account.
  - The last active Super Admin cannot be deactivated or deleted.
  - Inactive accounts (`is_active=False`) are rejected at login with a uniform error (`Invalid email or password.`).

---

## 3. Initial Super Admin & Creating Additional Admins

1. **Initial Super Admin Setup (CLI only — no public signup):**
   ```powershell
   .\.venv\Scripts\flask.exe --app run.py create-superadmin
   ```
2. **Promoting an Existing Admin (if upgrading from an older admin-only database):**
   ```powershell
   .\.venv\Scripts\flask.exe --app run.py promote-superadmin --email admin@university.edu
   ```
3. **Creating Additional Admin Accounts:**
   Sign in as **Super Admin**, open **User Management** in the sidebar (`/admin/users/`), and click **Create Admin Account** (or run `.\.venv\Scripts\flask.exe --app run.py create-admin`).
