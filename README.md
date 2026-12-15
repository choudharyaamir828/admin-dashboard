# Portfolio Studio

The Django app serves the dashboard at `/dashboard/` on the backend. Run
`python manage.py runserver` from the backend with the dependencies in
`requirements/base.txt`. Sign in with an active Django staff superuser.
The existing Django admin is still available at `/admin/`.

The dashboard uses Django sessions and CSRF protection on the same origin.
It edits the configured profile, its projects, skills, gallery, and inbox.
Technology names are shared across profiles. Use the existing Django admin
for user accounts or to create a profile.

- `DASHBOARD_PROFILE` defaults to `aamir-khan`. Keep it aligned with the
  frontend's `VITE_PORTFOLIO_USERNAME`.
- `PORTFOLIO_URL` controls the View portfolio link. Defaults are
  `http://localhost:5173` during development and
  `https://aamir-choudhary-portfolio.vercel.app` in production.
- Images accept JPEG, PNG and WebP. Resumes accept PDF. Limit each upload to 5 MB.
- The local database and media are separate from the live service. Verify
  persistent database and media storage before relying on production edits.
  Never publish local SQLite databases, uploads, credentials or environment files.

Run `python manage.py migrate` for the backend notification settings table. Run
`python manage.py test admin_dashboard` for the isolated tests and run
`python manage.py collectstatic --noinput` as part of the production build.

## Email settings

Use `/dashboard/email/` to add or replace the encrypted Resend key for the
active profile. Confirm your Django password and send a test to the profile
email. Removing the dashboard key restores any server-wide setting. Revoke
the key separately in Resend. The sender domain is controlled by the server.

## Backend integration

This repository is a Django application for [new-portfolio](https://github.com/choudharyaamir828/new-portfolio).
It shares the backend's models and authentication. Clone the backend with
`git clone --recurse-submodules https://github.com/choudharyaamir828/new-portfolio.git`.
For an existing checkout, run `git submodule update --init --recursive` from the backend.
Run management commands from the backend, which contains `manage.py`.

Publish changes here first. Then update and commit the `admin_dashboard`
submodule reference in the backend to deploy that revision.
