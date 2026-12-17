# RAJLAXMI CAREER ACADEMY – Marathi Education Website

A responsive, multi-page **website platform** (not a mobile app) with a Flask backend, SQLite database, secure admin login, content uploads, lecture links, live-class announcements and notices.

## 1. Requirements
- Windows 10/11, macOS or Linux
- Python 3.10+
- Internet connection for Google Fonts (optional)

## 2. Run locally on Windows
Open Command Prompt / PowerShell in this project folder:

```powershell
py -m venv .venv
.venv\Scripts\activate
py -m pip install -r requirements.txt
copy .env.example .env
```

Edit `.env`. Set a strong `SECRET_KEY`, `ADMIN_USERNAME` and `ADMIN_PASSWORD`.
Then start:

```powershell
py run.py
```

Open `http://127.0.0.1:5000` in your browser.

**First-run admin credentials:** values from `.env`. If you do not create `.env`, the development fallback is `admin` / `ChangeMe123!`. Change this immediately; never deploy with the fallback.

## 3. Admin panel
- The public homepage, current affairs, advertisements, exam directory and general information pages can be viewed without signing in.
- Student and admin sign-in links are available from the site navigation.
- Sign in at `/account/login` using the admin credentials from `.env`.
- Successful admin login opens the admin dashboard; invalid credentials do not grant student access.
- `/admin` lets you publish current affairs and advertisements with an optional official website URL, image and PDF attachment, upload eBooks, add study materials for a specific exam, add lecture links, and create notices. Exam-specific study materials appear only in that exam's library. The published-content section includes delete controls for all uploaded materials, eBooks, lectures, notices, current affairs and advertisements.
- The navigation’s **ई-बुक / eBooks** tab opens `/ebooks`, where the public can read admin-uploaded PDFs.
- The navigation’s **संपर्क / Contact** tab displays the academy’s phone, WhatsApp and email details with direct call, message and email links.
- Add an eBook in Admin with its title, description and PDF. It appears in the eBook library, not as a homepage card.
- Public-post images open in an image viewer with zoom controls; attached PDFs open inline in a new tab.
- For local development, content is saved in `gyandeep.db` and files in `uploads/`. The Render Blueprint uses Supabase for durable database and file storage.
- The existing database is upgraded automatically to add the public-post PDF filename field.

## 4. Live classes and recorded lectures
This platform stores and displays your stream/video URLs. It does **not** itself encode or host a live broadcast.
Recommended simple workflow:
1. Create a YouTube channel and enable live streaming (YouTube may apply eligibility / activation delays).
2. Install OBS Studio and connect it to YouTube Live using YouTube's current setup instructions. Keep stream keys private.
3. Start the stream, copy the public or unlisted watch URL, then add it in Admin → Lecture / Live.
4. For recorded classes, upload the recording to YouTube as public/unlisted or to a video hosting provider, then add its URL.
5. Add a short description, exam category and scheduled time. Students click through to watch.

For private paid courses or protected video, use a proper video provider with signed URLs/DRM. Do not upload large public videos to low-cost shared hosting.

## 5. Data and security notes
- SQLite is suitable for a small pilot. For multiple admins, heavy traffic or production use, configure PostgreSQL with `DATABASE_URL`.
- Change `SECRET_KEY` and admin password before deployment.
- Use HTTPS in production. Do not run Flask debug mode publicly.
- Back up `gyandeep.db` and the `uploads/` directory regularly.
- The app includes password hashing, login protection, CSRF protection, upload extension checks, randomized upload filenames and an upload-size cap.
- Add rate limiting, email verification, roles, audit logs and cloud object storage before a large public launch.
- Admin account is provisioned on first start. To change credentials after first start, update the user password in a controlled admin migration/script; changing `.env` alone will not overwrite an existing account.

## 6. Deploy free with Render and durable content
The repository includes a `render.yaml` Blueprint for a free Render web service. In the Render Dashboard, create a new Blueprint and select this GitHub repository. Render generates `SECRET_KEY`; provide a unique `ADMIN_USERNAME` and strong `ADMIN_PASSWORD`.

Render's free service has an ephemeral filesystem, so this app is configured to keep its database and uploaded files in Supabase instead. Before the first deploy:
1. Create a Supabase project and copy its PostgreSQL connection string from **Project Settings → Database**. Use the **Session pooler** connection string and set it as Render's `DATABASE_URL`.
2. In Supabase Storage, create a **private** bucket named `admin-content`.
3. In Supabase project settings, copy the project URL to Render's `SUPABASE_URL`, and copy the `service_role` key to `SUPABASE_SERVICE_ROLE_KEY`. Keep the service-role key secret; add it only as a Render environment secret, never in source control or browser code.
4. Confirm Render has `STORAGE_BACKEND=supabase` and `SUPABASE_STORAGE_BUCKET=admin-content`, then deploy.

The Blueprint also attaches `rajlaxmi-career.academy.com` to this service. In your DNS provider, create a CNAME record with name `rajlaxmi-career` and target `gyandeep-education.onrender.com`. If using Cloudflare, set the record to **DNS only** while Render verifies the domain, then verify it in the Render Dashboard. Do not remove unrelated DNS records; Cloudflare DNS is free, but domain registration and renewal are separate.

The app stores content records in the configured PostgreSQL database and uploaded files in the private Supabase bucket. Signed download links expire after one hour and are regenerated when a file is opened. Existing SQLite records and files are not copied automatically; import any content you still have before switching the app to the new database and storage. Content already lost from Render's temporary filesystem cannot be recovered by this change.

Free service tiers have usage limits and may pause or suspend projects. Keep independent backups of the database and uploaded files for important content; no hosted service can guarantee data remains available forever without backups and account maintenance.

The admin account is created on first startup; changing the environment credentials later does not replace an existing account.

To reset the existing admin account once, leave `ADMIN_USERNAME` and `ADMIN_PASSWORD` set to the intended credentials, set `RESET_ADMIN_CREDENTIALS_ONCE` to `true` in the Render service Environment, and deploy. The app updates the saved admin account from those environment values and records that the one-time reset has run. After the deploy is live, remove `RESET_ADMIN_CREDENTIALS_ONCE` or set it to `false`. Do not share the password or delete the database to reset access.

Before public launch, configure domain + HTTPS, backups, privacy policy, terms, copyright permissions for uploaded material, and test uploads on the chosen host.

## 7. Student login
Student phone-and-password accounts are created by the Flask server and do not send SMS or require Firebase billing. Phone numbers are not verified in this mode, so a student can register a number they do not own; do not use the submitted number as proof of identity. Passwords are stored as hashes, not plaintext. Password reset is not available for these accounts. Existing Firebase email/password and Google login remain optional. To keep those options, configure Firebase project `dnyandeep-e7da0`:
1. To retain email/password or Google login, enable those providers under Authentication → Sign-in method.
2. Add `gyandeep-education.onrender.com` and `rajlaxmi-career.academy.com` under Authentication → Settings → Authorized domains.
3. Register a Web App and add its `FIREBASE_API_KEY` and `FIREBASE_APP_ID` to the Render service environment. `FIREBASE_PROJECT_ID` and `FIREBASE_AUTH_DOMAIN` are already set by the Render Blueprint.
4. Create a Firebase service-account key and set its complete JSON as the Render secret `FIREBASE_SERVICE_ACCOUNT_JSON`. Never commit this key or send it in chat.

Firebase email/password students must verify their email before they can access the student portal. Phone-and-password students enter their number in international format (for example, `+919876543210`) and create a password of at least eight characters. Students sign in at `/account/student-login`; successful student login opens the student dashboard, and this account is separate from the admin login. All learning pages require an authenticated student or admin. Firebase ID tokens are verified by the Flask server, and student sessions are not allowed to use admin tools. Existing student records are migrated to support phone-and-password accounts. A phone number already present on a Firebase student account cannot be claimed through password registration.

## 8. Current scope / next development phase
Included: authenticated multi-page website, role-based sign-in portal, responsive navigation, exam directory, study-material library, file uploads, lecture/stream URL publishing, notices, admin login and delete controls, student phone/password login, optional Firebase email/Google login, and student/admin landing pages.

Not yet included: student-specific progress dashboards, online exam engine/scoring, payment gateway, push notifications, direct live video hosting, analytics, multi-role admin, and in-browser video upload/stream transcoding. These need a separate implementation and hosting/provider choices.
