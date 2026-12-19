# all data access: the only file that touches the users dict
from datetime import datetime, timezone
_users = {1: "Asha", 2: "Ravi"}     #leading underscore = "private to this file"

def list_users(limit: int | None = None)-> list[dict]:
    items = [{"id": uid, "name": name} for uid,name in _users.items()]
    return items[:limit] if limit is not None else items

def get_user(user_id: int) -> dict | None:
    return {"id": user_id, "name": _users[user_id]} if user_id in _users else None

def delete_user(user_id: int)-> bool:
    if user_id not in _users: return False
    else:
        del _users[user_id]
        return True

_notes: dict[int,dict] = {}     # note[] = {id,{id, title, body, created_at}}
_next_id = 0

def create_note (title: str, body: str) -> dict:
    global _next_id
    note = {"id": _next_id, "title": title, "body": body, "created_at": datetime.now(timezone.utc)}
    _notes[_next_id] = note
    _next_id+=1
    return note

def list_notes(limit: int, offset: int)-> list[dict]:
    notes = [_notes[key] for key in range(offset, min(offset+limit, len(_notes)))]
    return notes

def get_note(note_id)-> dict | None:
    if note_id not in _notes:
        return None
    return _notes[note_id]
