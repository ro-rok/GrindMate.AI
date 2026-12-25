"""Imports are staged, approved and reversible; existing records survive the move to one catalog."""
from datetime import datetime, timezone

from bson import ObjectId

from app.catalog import migrate, parse, sources
from app.db import get_database

HEADER = "Difficulty,Title,Frequency,Acceptance Rate,Link,Topics\n"


def line(name, frequency=50, difficulty="EASY", topics="Array"):
    slug = name.lower().replace(" ", "-")
    return f'{difficulty},{name},{frequency},45%,https://leetcode.com/problems/{slug}/,"{topics}"\n'


def upload(admin, rows, company="Initech", timeframe="all_time", **extra):
    body = {"format": "csv", "content": HEADER + "".join(rows), "company": company, "timeframe": timeframe,
            "source_name": "synthetic", "license": "Made up for this test", "snapshot_date": "2026-07-12", **extra}
    r = admin.post("/api/admin/catalog/imports", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def act(admin, staged, action):
    return admin.post(f"/api/admin/catalog/imports/{staged['import']['id']}/{action}", json={})


def listing(browser, company="initech"):
    return {q["title"]: q for q in browser.get(f"/companies/{company}/questions.json", params={"timeframe": "all_time"}).json()}


def test_nothing_changes_until_an_admin_approves(admin, raw):
    staged = upload(admin, [line("Alpha"), line("Beta")])
    assert staged["counts"]["new_problems"] == 2 and staged["counts"]["new_companies"] == 1
    assert raw.problems.count_documents({}) == raw.companies.count_documents({}) == 0
    assert act(admin, staged, "activate").status_code == 200
    assert set(listing(admin)) == {"Alpha", "Beta"}


def test_importing_the_same_file_twice_adds_nothing(admin, raw):
    first = upload(admin, [line("Alpha")])
    act(admin, first, "activate")
    again = upload(admin, [line("Alpha")])
    assert again["import"]["id"] == first["import"]["id"]
    assert act(admin, again, "activate").status_code == 200
    assert raw.problems.count_documents({}) == raw.associations.count_documents({}) == 1


def test_one_problem_is_shared_by_companies_and_solved_under_all(admin, person, raw):
    act(admin, upload(admin, [line("Alpha")], company="Initech"), "activate")
    act(admin, upload(admin, [line("Alpha", frequency=90)], company="Globex"), "activate")
    assert raw.problems.count_documents({}) == 1 and raw.associations.count_documents({}) == 2
    ada = person()
    alpha = listing(ada)["Alpha"]
    assert ada.post(f"/questions/{alpha['id']}/solve", json={}).status_code == 200
    assert listing(ada, "globex")["Alpha"]["solved"] is True
    assert listing(ada, "initech")["Alpha"]["frequency"] != listing(ada, "globex")["Alpha"]["frequency"]


def test_the_preview_counts_changes_and_a_missing_row_is_retired_not_deleted(admin, person, raw):
    act(admin, upload(admin, [line("Alpha", 50), line("Beta", 40)]), "activate")
    ada = person()
    beta = listing(ada)["Beta"]["id"]
    ada.post(f"/questions/{beta}/solve", json={})

    staged = upload(admin, [line("Alpha", 75), line("Gamma", 10)])
    counts = staged["counts"]
    assert (counts["added"], counts["modified"], counts["removed"]) == (1, 1, 1)
    act(admin, staged, "activate")
    assert set(listing(ada)) == {"Alpha", "Gamma"}
    assert raw.problems.count_documents({}) == 3
    assert raw.user_questions.count_documents({"solved": True}) == 1
    assert ada.get(f"/questions/{beta}").status_code == 200


def test_a_partial_list_retires_nothing(admin, raw):
    act(admin, upload(admin, [line("Alpha"), line("Beta")]), "activate")
    staged = upload(admin, [line("Gamma")], partial=True)
    assert staged["counts"]["removed"] == 0
    act(admin, staged, "activate")
    assert set(listing(admin)) == {"Alpha", "Beta", "Gamma"}


def test_rollback_restores_the_previous_catalog_and_keeps_learner_work(admin, person, raw):
    act(admin, upload(admin, [line("Alpha", 50), line("Beta", 40)]), "activate")
    second = upload(admin, [line("Alpha", 75), line("Gamma", 10), line("Delta", 5)])
    act(admin, second, "activate")
    ada = person()
    gamma = listing(ada)["Gamma"]["id"]
    ada.post(f"/questions/{gamma}/hints/1/unlock", json={})  # work on a problem that only the second import added

    assert act(admin, second, "rollback").status_code == 200
    rows = listing(admin)
    assert set(rows) == {"Alpha", "Beta"}
    assert rows["Alpha"]["frequency"] == 50
    assert raw.problems.find_one({"_id": ObjectId(gamma)})["removed"] is True  # hidden, not lost
    assert raw.problems.count_documents({"slug": "delta"}) == 0
    assert raw.hint_unlocks.count_documents({}) == 1


def test_only_the_latest_import_can_be_rolled_back(admin, raw):
    first = upload(admin, [line("Alpha")])
    act(admin, first, "activate")
    act(admin, upload(admin, [line("Beta")]), "activate")
    assert act(admin, first, "rollback").status_code == 409


def test_an_admin_correction_is_not_overwritten_by_an_import(admin, raw):
    act(admin, upload(admin, [line("Alpha")]), "activate")
    pid = str(raw.problems.find_one({})["_id"])
    assert admin.patch(f"/api/admin/questions/{pid}", json={"difficulty": "HARD"}).status_code == 200
    act(admin, upload(admin, [line("Alpha", frequency=60)]), "activate")
    assert raw.problems.find_one({})["difficulty"] == "HARD"


def test_a_second_catalog_change_waits_its_turn(admin, raw):
    staged = upload(admin, [line("Alpha")])
    raw.locks.insert_one({"_id": "catalog", "owner": "other", "expires_at": datetime(2099, 1, 1, tzinfo=timezone.utc)})
    assert act(admin, staged, "activate").status_code == 409
    assert raw.problems.count_documents({}) == 0


def test_bad_rows_are_reported_and_never_stored_as_links():
    text = (HEADER + line("Alpha") + "EASY,Evil,1,1%,https://evil.example/problems/evil/,\n"
            + "IMPOSSIBLE,Odd,1,1%,https://leetcode.com/problems/odd/,\n" + ",,,,,\n")
    rows, errors = parse.parse_csv(text, "Initech", "all_time")
    assert [r["title"] for r in rows] == ["Alpha"]
    assert len(errors) == 3
    assert rows[0]["link"] == "https://leetcode.com/problems/alpha/"


def test_the_source_archive_is_read_in_memory_and_ignores_other_paths():
    import io
    import tarfile

    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for name in ["repo-sha/Initech/5. All.csv", "repo-sha/../../5. All.csv", "repo-sha/Initech/notes.txt"]:
            data = (HEADER + line("Alpha")).encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    rows, errors = sources.rows_from_archive(buffer.getvalue())
    assert [(r["company"], r["timeframe"]) for r in rows] == [("Initech", "all_time")] and errors == []


# ---- existing data ----

def old_row(raw, company_id, title, timeframe, **extra):
    slug = title.lower().replace(" ", "-")
    return raw.questions.insert_one({
        "title": title, "titleSlug": slug, "difficulty": "EASY", "topics": "Array", "timeframe": timeframe,
        "link": f"https://leetcode.com/problems/{slug}/", "company_id": company_id, "frequency": 10, "acceptance_rate": 0.45, **extra,
    }).inserted_id


def test_migration_keeps_progress_and_can_be_undone(person, raw, run):
    ada = person()
    me = ObjectId(ada.id)
    one = raw.companies.insert_one({"name": "Initech", "slug": "initech"}).inserted_id
    two = raw.companies.insert_one({"name": "Globex", "slug": "globex"}).inserted_id
    a = old_row(raw, one, "Alpha", "all_time")
    b = old_row(raw, two, "Alpha", "30_days")
    early, late = datetime(2026, 1, 1, tzinfo=timezone.utc), datetime(2026, 2, 1, tzinfo=timezone.utc)
    raw.user_questions.insert_many([
        {"user_id": me, "question_id": a, "solved": False, "time_spent_seconds": 30},
        {"user_id": me, "question_id": b, "solved": True, "solved_at": early, "time_spent_seconds": 90, "updated_at": late},
    ])
    raw.hint_unlocks.insert_one({"user_id": me, "question_id": b, "hint_level": 1, "unlocked_at": early})
    raw.chat_messages.insert_one({"user_id": me, "question_id": b, "role": "user", "content": "hello", "created_at": early})
    everything = lambda: {n: sorted(map(repr, raw[n].find({}))) for n in ("questions", "user_questions", "hint_unlocks", "chat_messages")}
    before = everything()

    dry, _ = run(lambda: migrate.build_report(get_database()))
    assert (dry["canonical_problems"], dry["duplicate_rows_merged"]) == (1, 1) and everything() == before

    run(lambda: migrate.apply(get_database()))
    assert raw.problems.count_documents({}) == 1 and raw.associations.count_documents({}) == 2
    record = raw.user_questions.find_one({})
    assert (record["solved"], record["time_spent_seconds"], raw.user_questions.count_documents({})) == (True, 120, 1)
    for old in (a, b):  # saved links to either old id still open the problem
        assert ada.get(f"/questions/{old}").json()["solved"] is True, old
    assert raw.hint_unlocks.find_one({})["question_id"] == raw.problems.find_one({})["_id"]

    run(lambda: migrate.apply(get_database()))  # running it again changes nothing
    assert raw.problems.count_documents({}) == 1 and raw.associations.count_documents({}) == 2

    run(lambda: migrate.rollback(get_database()))
    assert everything() == before
    assert raw.problems.count_documents({}) == raw.associations.count_documents({}) == 0


def test_migration_keeps_an_entry_current_if_any_of_its_old_rows_is(raw, run):
    company = raw.companies.insert_one({"name": "Initech", "slug": "initech"}).inserted_id
    gone = {"metadata": {"removed_on": "2026-01-01"}}
    old_row(raw, company, "Alpha", "30_days", **gone)
    old_row(raw, company, "Alpha", "30_days")
    old_row(raw, company, "Beta", "30_days", **gone)
    old_row(raw, company, "Beta", "30_days", **gone)

    run(lambda: migrate.apply(get_database()))
    active = {raw.problems.find_one({"_id": a["problem_id"]})["slug"]: a["active"] for a in raw.associations.find({})}
    assert active == {"alpha": True, "beta": False}
