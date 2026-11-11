"""
Node availability tests — defaults, idempotence, history, authorization.
"""
from r2lab_api.config import settings

from tests.conftest import auth


def put(client, token, node, status, reason=None):
    body = {"status": status}
    if reason is not None:
        body["reason"] = reason
    return client.put(f"/nodes/{node}/availability", json=body,
                      headers=auth(token))


class TestRead:

    def test_default_is_ok(self, client):
        r = client.get("/nodes/12/availability")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"
        assert r.json()["since"] is None

    def test_list_empty_by_default(self, client):
        r = client.get("/nodes/availability")
        assert r.status_code == 200
        assert r.json() == []

    def test_open_read_needs_no_token(self, client, admin_token):
        put(client, admin_token, 5, "ko", "broken CMC")
        assert client.get("/nodes/availability").status_code == 200
        assert client.get("/nodes/5/availability/history").status_code == 200

    def test_node_range(self, client):
        assert client.get("/nodes/0/availability").status_code == 404
        top = settings.node_max
        assert client.get(f"/nodes/{top}/availability").status_code == 200
        assert client.get(f"/nodes/{top + 1}/availability").status_code == 404


class TestSet:

    def test_requires_admin(self, client, user_token):
        body = {"status": "ko"}
        assert client.put("/nodes/3/availability", json=body).status_code == 401
        r = client.put("/nodes/3/availability", json=body,
                       headers=auth(user_token))
        assert r.status_code == 403

    def test_mark_ko_with_reason(self, client, admin_token):
        r = put(client, admin_token, 7, "ko", "ssh unreachable")
        assert r.status_code == 200
        body = r.json()
        assert (body["status"], body["reason"]) == ("ko", "ssh unreachable")
        assert body["set_by"] == "admin@test.com"
        assert body["since"] is not None
        listing = client.get("/nodes/availability").json()
        assert [x["node_id"] for x in listing] == [7]

    def test_invalid_status(self, client, admin_token):
        assert put(client, admin_token, 7, "maybe").status_code == 422

    def test_out_of_range(self, client, admin_token):
        assert put(client, admin_token, 0, "ko").status_code == 404
        assert put(client, admin_token,
                   settings.node_max + 1, "ko").status_code == 404

    def test_back_to_ok_clears_reason(self, client, admin_token):
        put(client, admin_token, 7, "ko", "ssh unreachable")
        r = put(client, admin_token, 7, "ok", "ignored")
        assert (r.json()["status"], r.json()["reason"]) == ("ok", None)

    def test_idempotent(self, client, admin_token):
        first = put(client, admin_token, 7, "ko", "boom").json()
        again = put(client, admin_token, 7, "ko", "boom").json()
        assert first == again
        history = client.get("/nodes/7/availability/history").json()
        assert len(history) == 1

    def test_since_moves_only_on_status_change(self, client, admin_token):
        first = put(client, admin_token, 7, "ko", "boom").json()
        reworded = put(client, admin_token, 7, "ko", "boom again").json()
        assert reworded["reason"] == "boom again"
        assert reworded["since"] == first["since"]
        back = put(client, admin_token, 7, "ok").json()
        assert back["since"] >= first["since"]
        assert len(client.get("/nodes/7/availability/history").json()) == 3


class TestForgetAndHistory:

    def test_forget(self, client, admin_token, user_token):
        put(client, admin_token, 9, "ko", "dead")
        assert client.delete("/nodes/9/availability",
                             headers=auth(user_token)).status_code == 403
        r = client.delete("/nodes/9/availability", headers=auth(admin_token))
        assert r.status_code == 204
        assert client.get("/nodes/9/availability").json()["status"] == "ok"
        assert client.get("/nodes/availability").json() == []
        # forgetting twice is fine
        r = client.delete("/nodes/9/availability", headers=auth(admin_token))
        assert r.status_code == 204

    def test_history_most_recent_first(self, client, admin_token):
        put(client, admin_token, 4, "ko", "first")
        put(client, admin_token, 4, "ok")
        put(client, admin_token, 4, "ko", "second")
        put(client, admin_token, 6, "ko", "other node")
        history = client.get("/nodes/4/availability/history").json()
        assert [(e["status"], e["reason"]) for e in history] == [
            ("ko", "second"), ("ok", None), ("ko", "first")]
        limited = client.get("/nodes/4/availability/history?limit=1").json()
        assert len(limited) == 1
