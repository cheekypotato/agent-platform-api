# all data access: the only file that touches the users dict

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
