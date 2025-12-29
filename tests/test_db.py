import os
import tempfile
import unittest
import random

from app import db, seed_data


class TestDinoDoneDB(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "dinodone.db")
        self.rng = random.Random(42)
        db.init_database(self.db_path, self.rng)

    def tearDown(self):
        self.tmpdir.cleanup()

    def with_conn(self, fn):
        conn = db.connect(self.db_path)
        try:
            return fn(conn)
        finally:
            conn.close()

    def test_board_seeded(self):
        board = self.with_conn(db.get_board)
        self.assertGreaterEqual(len(board["actors"]), 2)
        self.assertGreaterEqual(len(board["pool"]), 1)

    def test_slugify_cases(self):
        cases = [
            (" Walking the dog ", "walking-the-dog"),
            ("Filling up the dishwasher", "filling-up-the-dishwasher"),
            ("Doing laundry!!!", "doing-laundry"),
            ("", ""),
            ("   ", ""),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(seed_data.slugify(value), expected)

    def test_actor_icon_paths(self):
        for actor in seed_data.ACTORS:
            with self.subTest(actor=actor):
                expected = f"/assets/actors/{seed_data.slugify(actor)}.png"
                self.assertEqual(seed_data.actor_icon_path(actor), expected)

    def test_chore_variant_paths(self):
        for chore in seed_data.CHORES:
            with self.subTest(chore=chore):
                expected = [
                    f"/assets/chores/{seed_data.slugify(chore)}_{idx + 1}.png"
                    for idx in range(3)
                ]
                self.assertEqual(seed_data.chore_variant_paths(chore, variants=3), expected)

    def test_get_chores_variants(self):
        def load(conn):
            return db.get_chores(conn)

        chores = self.with_conn(load)
        by_name = {chore["name"]: chore for chore in chores}
        for chore_name in seed_data.CHORES:
            with self.subTest(chore=chore_name):
                self.assertIn(chore_name, by_name)
                chore = by_name[chore_name]
                expected = seed_data.chore_variant_paths(chore_name, variants=3)
                actual = [variant["icon_path"] for variant in chore["variants"]]
                self.assertEqual(actual, expected)

    def test_move_logs_history(self):
        def get_first_copy(conn):
            return conn.execute("SELECT id FROM chore_copies LIMIT 1").fetchone()[0]

        copy_id = self.with_conn(get_first_copy)

        def move(conn):
            actor_id = conn.execute("SELECT id FROM actors LIMIT 1").fetchone()[0]
            db.move_copy(conn, copy_id, actor_id)
            return actor_id

        actor_id = self.with_conn(move)

        def check(conn):
            row = conn.execute("SELECT actor_id FROM chore_copies WHERE id = ?", (copy_id,)).fetchone()
            history = conn.execute("SELECT COUNT(*) FROM history WHERE copy_id = ?", (copy_id,)).fetchone()[0]
            return row[0], history

        actor_id_after, history_count = self.with_conn(check)
        self.assertEqual(actor_id_after, actor_id)
        self.assertEqual(history_count, 1)

    def test_move_copy_transitions(self):
        def load_ids(conn):
            copy_id = conn.execute(
                "SELECT id FROM chore_copies WHERE actor_id IS NULL AND archived = 0 LIMIT 1"
            ).fetchone()[0]
            actor_ids = [
                row[0] for row in conn.execute("SELECT id FROM actors ORDER BY id").fetchall()
            ]
            return copy_id, actor_ids

        copy_id, actor_ids = self.with_conn(load_ids)
        steps = [
            ("none_to_actor", actor_ids[0]),
            ("actor_to_actor", actor_ids[1] if len(actor_ids) > 1 else actor_ids[0]),
            ("actor_to_none", None),
        ]

        def history_count(conn):
            return conn.execute(
                "SELECT COUNT(*) FROM history WHERE copy_id = ?", (copy_id,)
            ).fetchone()[0]

        initial_history = self.with_conn(history_count)
        for index, (label, target_actor) in enumerate(steps, start=1):
            with self.subTest(step=label):
                self.with_conn(lambda conn: db.move_copy(conn, copy_id, target_actor))
                actor_id_after = self.with_conn(
                    lambda conn: conn.execute(
                        "SELECT actor_id FROM chore_copies WHERE id = ?", (copy_id,)
                    ).fetchone()[0]
                )
                self.assertEqual(actor_id_after, target_actor)
                self.assertEqual(self.with_conn(history_count), initial_history + index)

    def test_display_from_filters(self):
        board = self.with_conn(db.get_board)
        self.assertGreaterEqual(len(board["pool"]), 1)

        def clear(conn):
            db.clear_board(conn)

        self.with_conn(clear)

        board_after = self.with_conn(db.get_board)
        self.assertEqual(len(board_after["pool"]), 0)

    def test_refresh_pool_archives_old(self):
        def count_active_pool(conn):
            return conn.execute(
                "SELECT COUNT(*) FROM chore_copies WHERE actor_id IS NULL AND archived = 0"
            ).fetchone()[0]

        before = self.with_conn(count_active_pool)
        self.with_conn(lambda conn: db.refresh_pool(conn, random.Random(7)))
        after = self.with_conn(count_active_pool)
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
