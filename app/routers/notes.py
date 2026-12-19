from fastapi import APIRouter, HTTPException, Depends
from app import store
from typing import Annotated
from app.schemas import NoteIn, NoteOut

router = APIRouter(prefix="/notes", tags=["notes"])

#These functions under @router.... are called handlers coz they handle the routed request

def pagination(limit: int = 20, offset:int = 0):
    return {'limit': min(limit,100), 'offset': offset}

def get_note_or_404(note_id: int):
    note = store.get_note(note_id)
    if not note:
        raise HTTPException(status_code=404)
    return note

@router.post("", status_code=201)
def create_note(note: NoteIn) -> NoteOut:      #We used the parameter of the class NoteIn, so that the function fetches this parameter from the JSON body and not from the query  
   return store.create_note(note.title,note.body)

@router.get("")
def list_notes(page: Annotated[dict, Depends(pagination)]) -> list[NoteOut]:    #Due to Depends, pagination is called first with query params,it returns the page dict which is passed to this func. parameters for pagination are filled from query because same variable names
   return store.list_notes(page['limit'], page['offset'])

@router.get("/{note_id}")
def get_note(note: Annotated[dict, Depends(get_note_or_404)])-> NoteOut:     # note_id for get_note_or_400 is filled from route
  # if dependency check fails, the func never executes so print doesnt run actually then.
  print("He ran very fast...")
  return note