def auth(sub="user1", admin=False):
    return {"Authorization": f"Bearer dev:{sub}:{sub}@example.com" + (":admin" if admin else "")}
