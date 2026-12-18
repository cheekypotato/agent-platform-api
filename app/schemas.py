# We need to create a schema for note because it is not a simple parameter that can be fetched from the query. It has to be fetched from the JSON body in a POST request. 
from pydantic import BaseModel, Field

class NoteIn(BaseModel):
    title : str = Field(min_length=1, max_length=100)
    body : str = Field(default="",max_length=10000)
