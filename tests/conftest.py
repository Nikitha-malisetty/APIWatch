import os
import tempfile

# Tests use their own temporary database, never your real one
folder = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{folder}/test.db"
os.environ["SMTP_HOST"] = ""  # print alerts, don't email
