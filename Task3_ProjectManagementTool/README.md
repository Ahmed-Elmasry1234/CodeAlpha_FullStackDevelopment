# TeamLane: Project Management Tool

CodeAlpha Full Stack Development internship, Task 3 (with the WebSocket bonus).

A collaborative task board, built with Django, Django Channels, HTML, CSS and JavaScript.

## Features
- Register, log in and log out
- Group projects: the owner adds and removes members
- Boards with To do, In progress and Done columns
- Task cards with assignee and due date; move them by drag and drop or from a menu
- Comments inside each task
- Notifications for new members, assignments, status changes and comments
- Live updates over WebSockets: boards, comments and notifications change without reloading
- Warning and protection when two people edit the same task
- Admin panel

## Run
Python 3.12 or newer.

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_demo YOUR_USERNAME
python manage.py runserver
```

Open http://127.0.0.1:8000/ and log in. `seed_demo` is optional and adds an example project to your account.

To see live updates, register a second user in a private browser window, add that user to your project, and open the same board in both windows.

## Test
```bash
python manage.py test
```

## Design notes
- Only project members can see or change a project. Others get "page not found".
- WebSockets check the login, the project membership and the page origin.
- Live messages are sent only after the database change is saved.

## Limitations
For local development. Live messages work inside one server process; for more than one, use `channels_redis`. No e-mail notifications, file attachments or login rate limiting. Before public use set `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY` and `DJANGO_ALLOWED_HOSTS`, run with `daphne config.asgi:application` and serve static files separately.

## Credits
Font: IBM Plex Sans (SIL Open Font License, see `board/static/board/fonts/`).
