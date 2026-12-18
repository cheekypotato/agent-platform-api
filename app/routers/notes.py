from fastapi import APIRouter, HTTPException
from app import store
from app.schemas import NoteIn
router = APIRouter(prefix="/notes", tags=["notes"])

@router.post("", status_code=201)
def create_note(note: NoteIn) -> dict:      #We used the parameter of the class NoteIn, so that the function fetches this parameter from the JSON body and not from the query  
   return store.create_note(note.title,note.body)

@router.get("")
def list_notes():
   return store.list_notes()

@router.get("/{note_id}")
def get_note(note_id: int)-> NoteIn:
   note = store.get_note(note_id)
   if not note:
        raise HTTPException(status_code=404, detail= 'note not found')
   return note