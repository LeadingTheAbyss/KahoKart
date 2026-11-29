"""CommerceAdapter: the only tools the agent can use. None of them can pay."""

from typing import Protocol

from . import db, geo, providers
from .catalog import Product


class CommerceAdapter(Protocol):
    def search(self, category: str) -> list[Product]: ...
    def add_to_cart(self, device_id: str, product_id: str, packs: int, provider: str | None = None) -> None: ...
    def update_quantity(self, device_id: str, product_id: str, packs: int) -> None: ...
    def remove_item(self, device_id: str, product_id: str) -> None: ...
    def get_cart(self, device_id: str) -> list[tuple[Product, int]]: ...
    def clear_cart(self, device_id: str) -> None: ...
    def reverse_geocode(self, lat: float, lng: float, accuracy: float | None = None) -> geo.Place: ...


class MockAdapter:
    """Demo data only. A real adapter would wrap an actual quick-commerce app later."""

    def search(self, category: str) -> list[Product]:
        # offers from every connected provider (Blinkit / Zepto), best or preferred offer applied
        return providers.search(category)

    def add_to_cart(self, device_id: str, product_id: str, packs: int, provider: str | None = None) -> None:
        provider = provider or providers.resolve(product_id).store_id
        con = db.get()
        row = con.execute(
            "SELECT packs FROM cart WHERE device_id=? AND product_id=?", (device_id, product_id)
        ).fetchone()
        if row:
            con.execute(
                "UPDATE cart SET packs=?, provider=? WHERE device_id=? AND product_id=?",
                (row["packs"] + packs, provider, device_id, product_id),
            )
        else:
            con.execute(
                "INSERT INTO cart(device_id, product_id, packs, provider) VALUES(?,?,?,?)",
                (device_id, product_id, packs, provider),
            )
        con.commit()

    def update_quantity(self, device_id: str, product_id: str, packs: int) -> None:
        con = db.get()
        con.execute("UPDATE cart SET packs=? WHERE device_id=? AND product_id=?", (packs, device_id, product_id))
        con.commit()

    def remove_item(self, device_id: str, product_id: str) -> None:
        con = db.get()
        con.execute("DELETE FROM cart WHERE device_id=? AND product_id=?", (device_id, product_id))
        con.commit()

    def get_cart(self, device_id: str) -> list[tuple[Product, int]]:
        rows = (
            db.get()
            .execute("SELECT product_id, packs, provider FROM cart WHERE device_id=? ORDER BY rowid", (device_id,))
            .fetchall()
        )
        return [(providers.resolve(r["product_id"], provider=r["provider"] or None), r["packs"]) for r in rows]

    def clear_cart(self, device_id: str) -> None:
        db.get().execute("DELETE FROM cart WHERE device_id=?", (device_id,))
        db.get().commit()

    def reverse_geocode(self, lat: float, lng: float, accuracy: float | None = None) -> geo.Place:
        return geo.reverse(lat, lng, accuracy)


adapter: CommerceAdapter = MockAdapter()
