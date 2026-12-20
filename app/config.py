import os
from dotenv import load_dotenv

load_dotenv()
JWT_SECRET = os.environ['JWT_SECRET']
