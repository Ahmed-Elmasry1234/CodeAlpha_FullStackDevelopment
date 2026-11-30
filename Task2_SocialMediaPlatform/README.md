# Quad: Social Media Platform

CodeAlpha Full Stack Development internship, Task 2.

A small social network for students, built with Django, HTML, CSS and JavaScript.

## Features
- Register, log in and log out
- User profiles with name, bio and location
- Posts and comments, with delete for the owner
- Like and follow, updated without reloading the page
- Feed with your posts and the people you follow
- Explore page, people search, follower and following lists, suggestions
- Admin panel

## Run
Python 3.12 or newer.

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py createsuperuser
python manage.py runserver
```

- Site: http://127.0.0.1:8000/
- Admin panel: http://127.0.0.1:8000/admin/

`seed_demo` adds three example accounts (marked "demo") with a few posts. Nobody can log in to them.

## Test
```bash
python manage.py test
```

## Design notes
- Database constraints allow one like per user and post, one follow per pair, and no self-follow.
- Every change needs a login, a POST request and a CSRF token.
- Text from users is shown as plain text.
- Like and follow buttons still work without JavaScript.

## Limitations
For local development. No image upload, private accounts, password reset by e-mail, rate limiting or moderation tools beyond the admin panel. Before public use set `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY` and `DJANGO_ALLOWED_HOSTS`, and use a production server.

## Credits
Font: Atkinson Hyperlegible Next (SIL Open Font License, see `social/static/social/fonts/`).
