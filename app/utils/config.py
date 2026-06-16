import os
from dotenv import load_dotenv
from pydantic import Field, computed_field
from pydantic_settings import BaseSettings

load_dotenv()

class Settings(BaseSettings):
    db_url:str=Field(alias="POSTGRES_URL")

    class Config:
        populate_by_name=True

settings=Settings()