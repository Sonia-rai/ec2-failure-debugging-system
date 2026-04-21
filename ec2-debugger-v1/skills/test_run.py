import os

print("KEY:", os.getenv("AWS_ACCESS_KEY_ID"))
print("SECRET:", os.getenv("AWS_SECRET_ACCESS_KEY"))
print("TOKEN:", os.getenv("AWS_SESSION_TOKEN"))