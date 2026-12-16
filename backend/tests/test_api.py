import json
import time

from conftest import DEMO, garment_png


def make_user(client, quiz=True):
    u = client.post("/api/users", json={"name": "Spring"}).json()
    if quiz:
        r = client.put(f"/api/users/{u['id']}/quiz",
                       json={"styles": ["minimalist", "business"], "colors": ["navy"], "occasions": ["work"]})
        assert r.status_code == 200, r.text
        assert r.json()["archetype"]
    return u


def upload(client, uid, data, category, name=None):
    files = {"file": ("x.png", data, "image/png")}
    form = {"category": category} | ({"name": name} if name else {})
    r = client.post(f"/api/users/{uid}/items", files=files, data=form)
    assert r.status_code == 201, r.text
    return r.json()


def test_health_and_meta(client):
    assert client.get("/api/health").json()["status"] == "ok"
    meta = client.get("/api/meta").json()
    assert "minimalist" in meta["quiz"]["styles"]["options"]
    assert "navy" in meta["colors"]


def test_full_flow(client):
    u = make_user(client)
    uid = u["id"]
    top = upload(client, uid, garment_png((240, 240, 240)), "top", "white shirt")
    bottom = upload(client, uid, garment_png((30, 40, 80)), "bottom")
    shoes = upload(client, uid, garment_png((20, 20, 20), "ellipse"), "shoes")
    assert bottom["color"] == "navy"
    assert top["cutout_url"].endswith(".png")
    assert client.get(top["cutout_url"]).status_code == 200

    items = client.get(f"/api/users/{uid}/items").json()
    assert len(items) == 3

    outfits = client.get(f"/api/users/{uid}/outfits", params={"occasion": "work", "temp_c": 18}).json()
    assert outfits and {i["id"] for i in outfits[0]["items"]} == {top["id"], bottom["id"], shoes["id"]}

    ids = [i["id"] for i in outfits[0]["items"]]
    assert client.post(f"/api/users/{uid}/events", json={"kind": "wear", "item_ids": ids}).status_code == 201
    ins = client.get(f"/api/users/{uid}/insights").json()
    assert ins["total_items"] == 3 and ins["worn_last_30_days"] == 3 and ins["utilization"] == 1.0

    # dislike removes the combination
    client.post(f"/api/users/{uid}/events", json={"kind": "dislike", "item_ids": ids})
    assert client.get(f"/api/users/{uid}/outfits").json() == []

    r = client.patch(f"/api/items/{top['id']}", json={"color": "beige", "price": 30})
    assert r.json()["color"] == "beige" and r.json()["price"] == 30
    assert client.patch(f"/api/items/{top['id']}", json={"color": "chartreuse"}).status_code == 422
    assert client.delete(f"/api/items/{shoes['id']}").status_code == 204
    assert len(client.get(f"/api/users/{uid}/items").json()) == 2


def test_tryon_overlay_job(client):
    uid = make_user(client, quiz=False)["id"]
    top = upload(client, uid, garment_png((200, 30, 40)), "top")
    photo = (DEMO / "user-photo.jpg").read_bytes()
    r = client.post(f"/api/users/{uid}/tryon", files={"photo": ("me.jpg", photo, "image/jpeg")},
                    data={"item_ids": json.dumps([top["id"]])})
    assert r.status_code == 202, r.text
    job = r.json()
    for _ in range(100):
        job = client.get(f"/api/tryon/{job['id']}").json()
        if job["status"] in ("done", "failed"):
            break
        time.sleep(0.2)
    assert job["status"] == "done", job
    assert client.get(job["result_url"]).status_code == 200


def test_validation_errors(client):
    uid = make_user(client, quiz=False)["id"]
    assert client.get("/api/users/nope").status_code == 404
    assert client.put(f"/api/users/{uid}/quiz", json={"styles": ["goth-cowboy"]}).status_code == 422
    r = client.post(f"/api/users/{uid}/items", files={"file": ("x.txt", b"not an image", "text/plain")})
    assert r.status_code == 422
    r = client.post(f"/api/users/{uid}/events", json={"kind": "wear", "item_ids": ["someone-elses"]})
    assert r.status_code == 422
