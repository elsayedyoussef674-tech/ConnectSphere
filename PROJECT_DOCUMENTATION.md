# ConnectSphere

ConnectSphere is a university social-networking project built with Django, Python, MariaDB, Django templates, HTML, and CSS.

## Main features

- User registration and login using username or email.
- Profile editing, profile photo upload, and profile photo removal.
- Feed posts with Public or Friends Only visibility.
- Multiple images per regular post (up to 10 images, 5 MB each; JPG, PNG, and WEBP).
- Edit and delete post actions restricted to the post owner.
- Like, Love, and Insightful reactions.
- Comments on posts.
- Find People, friend requests, accept/decline/cancel requests, and friends list.
- Groups: create, explore, join, leave, view members, and publish group-only posts.
- Group creators are automatically added as Admin members.

## Privacy rules

1. Public non-group posts can be viewed by signed-in users.
2. Friends Only non-group posts can be viewed by the author and users with an Accepted friendship in either direction.
3. Group posts, group members, and group content are visible only to group members.
4. Reaction and comment endpoints check post visibility on the server.
5. Post edit and delete endpoints are restricted to the post owner.
6. A group's only Admin cannot leave, preventing a group from becoming adminless.

## Database

The project uses MariaDB. Core tables:

- `users`
- `friendships`
- `groups`
- `posts`
- `post_images`
- `comments`
- `reactions`
- `group_members`

Django models map to existing tables with `managed = False`. Do not use Django migrations to create or alter these project tables. The `django_session` table is different: it is a Django framework table and should be created with `python manage.py migrate`.

### Group membership schema

`group_members` uses a composite primary key of `(group_id, user_id)`, with `role` values `Admin` or `Member` and a `joined_at` timestamp. This matches the SQL DDL supplied for the project.

## Local setup

1. Create and activate a Python virtual environment.
2. Install the project's dependencies (including Django and Pillow).
3. Configure MariaDB connection settings in the project's settings file.
4. Ensure the `connectsphere` database and its tables have been created from the project's SQL DDL.
5. Run framework migrations for Django-managed framework tables:

   ```bash
   python manage.py migrate
   ```

6. Start the development server:

   ```bash
   python manage.py runserver
   ```

7. Open `http://127.0.0.1:8000/` and use the app's login/register entry page.

Uploaded media is stored under the configured `MEDIA_ROOT` and served through `MEDIA_URL` while `DEBUG=True`.

## Manual test checklist

### Accounts and profiles
- Register a user with a full name, unique username, email, and password.
- Confirm login works with both username and email.
- Upload, replace, and remove a profile photo.
- Edit full name, username, and bio.

### Friends and privacy
- Create two users and send a friend request.
- Accept the request and verify that Friends Only posts become visible to both friends.
- Verify a non-friend cannot see Friends Only posts.
- Verify Public posts remain visible to signed-in non-friends.
- Decline or cancel a request and verify a new request can be sent.

### Posts
- Create a text post, an image-only post, and a post with multiple images.
- Verify the 10-image and 5 MB limits and supported image formats.
- Edit a post, remove an existing image, add another image, and save.
- Verify another user cannot edit or delete the post.
- Verify reactions and comments work for posts the viewer is allowed to see.

### Groups
- Create a group and verify its creator is listed as Admin.
- Join the group with a second user.
- Verify a non-member cannot view group posts or members.
- Publish a group post and verify only members see it in the group and feed.
- Leave as a normal member.
- Verify the only Admin cannot leave the group.

## Important notes

- Run the manual checklist in a local development environment before presenting or deploying the project.
- This repository documentation does not claim that browser-based end-to-end tests have been executed.
- For production deployment, configure a production web server, static/media storage, environment-based secrets, HTTPS, and `DEBUG=False`.
