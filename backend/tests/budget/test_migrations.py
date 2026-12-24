from pathlib import Path

from foyer.backup import database


def test_colour_migration_only_touches_untouched_seeded_boxes(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    database.upgrade(path, "0002")
    with database.connect(path) as connection:
        connection.execute("UPDATE boxes SET color = 'brown' WHERE name = 'Transport'")
        connection.execute("UPDATE boxes SET deleted_at = '2026-01-01' WHERE name = 'Cadeaux'")
        connection.execute(
            "INSERT INTO boxes (name, icon, color, position) "
            "VALUES ('Alimentation', 'cart', 'orange', 99)"
        )
    database.upgrade(path, "0003")
    with database.connect(path) as connection:
        rows = connection.execute("SELECT name, color FROM boxes ORDER BY id").fetchall()
    assert rows[0] == ("Revenus", "cyan")
    assert rows[3] == ("Alimentation", "green")
    assert rows[4] == ("Transport", "brown")
    assert rows[10] == ("Cadeaux", "fuchsia")
    assert rows[-1] == ("Alimentation", "orange")


def test_repayment_line_migration_keeps_the_loan_history(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    database.upgrade(path, "0010")
    with database.connect(path) as connection:
        connection.execute(
            "INSERT INTO loans (id, name, remaining_cents, note) VALUES (1, 'Prêt', 5, '')"
        )
        connection.execute(
            "INSERT INTO loan_snapshots (loan_id, on_date, remaining_cents) "
            "VALUES (1, '2026-01-01', 5)"
        )
    database.upgrade(path)
    with database.connect(path) as connection:
        assert connection.execute("SELECT repayment_line_id FROM loans").fetchall() == [(None,)]
        assert connection.execute("SELECT count(*) FROM loan_snapshots").fetchone() == (1,)
