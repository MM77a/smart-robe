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


def test_style_dna_and_wanted_vs_owned(client):
    uid = client.post("/api/users", json={"name": "Dna"}).json()["id"]
    assert client.get(f"/api/users/{uid}/style-dna").json()["overall"]["n_images"] == 0
    for i, color in enumerate([(20, 20, 20), (200, 30, 40), (240, 240, 230)]):
        r = client.post(f"/api/users/{uid}/items", files={"file": (f"g{i}.png", garment_png(color), "image/png")},
                        data={"category": "top"})
        assert r.status_code == 201
    for src, color in (("liked", (180, 140, 90)), ("saved", (90, 60, 30)), ("purchased", (20, 20, 20))):
        r = client.post(f"/api/users/{uid}/inspirations",
                        files={"file": ("x.png", garment_png(color, "ellipse"), "image/png")},
                        data={"source": src, "taken_at": "2026-10-01T00:00:00Z"})
        assert r.status_code == 201, r.text
        assert len(r.json()["top_styles"]) == 3
    assert client.post(f"/api/users/{uid}/inspirations", files={"file": ("x.png", garment_png(), "image/png")},
                       data={"source": "stolen"}).status_code == 422
    xs = client.get(f"/api/users/{uid}/inspirations").json()
    assert len(xs) == 3
    dna = client.get(f"/api/users/{uid}/style-dna").json()
    assert dna["overall"]["n_images"] == 6
    shares = [s["share"] for s in dna["overall"]["styles"]]
    assert abs(sum(shares) - 1) < 0.01 and len(shares) == 16
    assert len(dna["overall"]["dimensions"]) == 5
    assert dna["wanted"]["n_images"] == 2 and dna["owned"]["n_images"] == 4
    cmp = dna["compare"]
    assert cmp["gaps"] and len(cmp["recreate"]) == 2 and cmp["distance"] is not None
    assert client.delete(f"/api/inspirations/{xs[0]['id']}").status_code == 204
    assert len(client.get(f"/api/users/{uid}/inspirations").json()) == 2


def test_taste_deck_like_becomes_inspiration(client):
    cards = client.get("/api/deck").json()
    assert len(cards) >= 3 and all(c["image_url"].startswith("/media/") for c in cards)
    assert "rel" not in cards[0]
    uid = client.post("/api/users", json={"name": "Deck"}).json()["id"]
    r = client.post(f"/api/users/{uid}/deck/{cards[0]['id']}")
    assert r.status_code == 201 and r.json()["source"] == "liked"
    assert r.json()["image_url"].endswith(".png")  # stored as a cut-out
    assert client.post(f"/api/users/{uid}/deck/nope").status_code == 404
    dna = client.get(f"/api/users/{uid}/style-dna").json()
    assert dna["wanted"]["n_images"] == 1 and dna["overall"]["styles"][0]["examples"]
