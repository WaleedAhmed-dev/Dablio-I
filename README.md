# Whatsapp Chat Analyzer

This is a small Flask application that parses WhatsApp chat exports and shows simple statistics.

Local run (Windows/macOS/Linux):

```bash
python -m venv venv
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt
python main.py
```

Deploy (Heroku / similar):

```
heroku create
git add .
git commit -m "Prepare for deploy"
git push heroku main
heroku config:set SECRET_KEY="your-production-secret"
heroku ps:scale web=1
```

Notes:
- Ensure you set `SECRET_KEY` in the environment for production.
- The app stores temporary pickled data under `data_cache/`; use persistent storage for long-lived data on production hosts.

Railway deployment (recommended quick option):

1. Push your repo to GitHub if not already:

```bash
git init
git add .
git commit -m "prepare for railway"
git branch -M main
git remote add origin <your-git-repo-url>
git push -u origin main
```

2. On Railway (https://railway.app):
	- Create an account and a new project -> "Deploy from GitHub".
	- Link your GitHub repo and select the repository.
	- Railway will auto-detect Python. If asked, set the start command to `gunicorn main:app` (Procfile is present).
	- In Railway project settings add an environment variable `SECRET_KEY` with a secure value.

3. Notes for Railway:
	- Railway provides ephemeral filesystem: `data_cache/` will be erased on redeploy/restart. For persistent storage, configure an S3 bucket or database and change the app to use it.
	- Free tier provides limited usage; your app may sleep if idle.

If you want, I can prepare a small change to store uploads in S3 instead of local disk — tell me if you prefer that.
