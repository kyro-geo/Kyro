from check_migrations import history_problems, name_problems


def test_names_need_a_unique_timestamp() -> None:
    assert name_problems(["20261218090000_core.sql", "20261218090100_money.sql"]) == []
    assert len(name_problems(["core.sql"])) == 1
    assert len(name_problems(["20261218090000_a.sql", "20261218090000_b.sql"])) == 1


def test_only_newer_migrations_may_be_added() -> None:
    path = "supabase/migrations/20261218090000_core.sql"
    assert history_problems(f"A\t{path}", "20261217000000") == []
    assert len(history_problems(f"A\t{path}", "20261219000000")) == 1
    assert len(history_problems(f"M\t{path}", "20261218090000")) == 1
    assert len(history_problems(f"D\t{path}", "20261218090000")) == 1
    assert history_problems("D\tsupabase/migrations/.gitkeep", "") == []
