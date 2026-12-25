"""
Refreshing the catalog from a source: permission first, nothing lost, nothing stale, reversible.
Every company and problem here is invented; only the file layout copies the community lists.
"""
import io
import json
import tarfile

import httpx
import pytest
from bson import ObjectId

from app.catalog import imports, parse, sources
from app.config import get_settings
from scripts import catalog as cli

HEADER = "Difficulty,Title,Frequency,Acceptance Rate,Link,Topics\n"
FILES = {"30_days": "1. Thirty Days.csv", "60_days": "2. Three Months.csv", "all_time": "5. All.csv"}
APPROVED = json.dumps([{"id": "liquidslr", "permission": "Invented permission for this test"}])


def line(name, frequency=50):
    slug = name.lower().replace(" ", "-")
    return f'EASY,{name},{frequency},0.0058,https://leetcode.com/problems/{slug}/,"Array"\n'


def checkout(root, lists):
    """{company: {timeframe: [rows]}} as folders of CSV files. An empty list is a header and nothing else."""
    for company, periods in lists.items():
        folder = root / company
        folder.mkdir(parents=True, exist_ok=True)
        for timeframe, rows in periods.items():
            (folder / FILES[timeframe]).write_text(HEADER + "".join(rows))
    return str(root)


def archive(lists):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as out:
        for company, periods in lists.items():
            for timeframe, rows in periods.items():
                data = (HEADER + "".join(rows)).encode()
                info = tarfile.TarInfo(f"repo-sha/{company}/{FILES[timeframe]}")
                info.size = len(data)
                out.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


@pytest.fixture
def github(monkeypatch, outside):
    """A pretend source repository: set .lists, .sha and .date, then fetch."""
    class Repo:
        lists, sha, date = {}, "a" * 40, "2026-12-20"

    previous = httpx.AsyncClient.send

    async def send(client, request, **k):
        if request.url.host == "api.github.com":
            outside.append(request.url.host)
            return httpx.Response(200, request=request, json=[{"sha": Repo.sha, "commit": {"committer": {"date": Repo.date + "T01:00:00Z"}}}])
        if request.url.host == "codeload.github.com":
            outside.append(request.url.host)
            return httpx.Response(200, request=request, content=archive(Repo.lists))
        return await previous(client, request, **k)

    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    return Repo


@pytest.fixture
def approved(monkeypatch):
    monkeypatch.setattr(get_settings(), "dataset_sources", APPROVED)


def fetch(admin, **body):
    r = admin.post("/api/admin/catalog/fetch-source", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def act(admin, staged, action="activate", **body):
    return admin.post(f"/api/admin/catalog/imports/{staged['import']['id']}/{action}", json=body)


def listing(browser, company, timeframe="all_time"):
    rows = browser.get(f"/companies/{company}/questions.json", params={"timeframe": timeframe}).json()
    return {r["title"]: r for r in rows}


def test_nothing_is_fetched_from_a_source_nobody_recorded_permission_for(admin, outside):
    r = admin.post("/api/admin/catalog/fetch-source", json={})
    assert r.status_code == 403 and r.json()["code"] == "source_not_approved"
    listed = admin.get("/api/admin/catalog/sources").json()["sources"]
    assert [s["approved"] for s in listed] == [False, False]
    assert "api.github.com" not in outside and "codeload.github.com" not in outside


def test_a_broken_source_setting_approves_nothing(monkeypatch):
    for text in ("not json", '{"id": "x"}', '[{"id": "x", "repo": "../../etc", "permission": "yes"}]'):
        monkeypatch.setattr(get_settings(), "dataset_sources", text)
        assert not any(s.approved for s in sources.registry().values())


def test_an_upload_has_to_say_what_allows_it(admin):
    body = {"format": "csv", "content": HEADER + line("Alpha"), "company": "Initech", "timeframe": "all_time"}
    assert admin.post("/api/admin/catalog/imports", json=body).status_code == 422


def test_a_fetch_records_where_the_data_came_from_and_is_not_repeated(admin, raw, github, approved, outside):
    github.lists = {"Initech": {"all_time": [line("Alpha")]}}
    staged = fetch(admin)
    record = staged["import"]
    assert (record["source_id"], record["commit"], record["snapshot_date"], record["complete"]) == ("liquidslr", "a" * 40, "2026-12-20", True)
    assert record["permission"] == "Invented permission for this test" and record["retrieved_at"]
    assert fetch(admin)["import"]["id"] == record["id"]  # still pending: the same one, not another
    act(admin, staged)
    outside.clear()
    again = fetch(admin)
    assert again["current"] is True and "codeload.github.com" not in outside
    assert raw.dataset_snapshots.count_documents({}) == 1


def test_an_emptied_period_and_a_departed_company_do_not_linger(admin, raw, github, approved):
    github.lists = {"Initech": {"30_days": [line("Alpha")], "all_time": [line("Alpha"), line("Beta")]},
                    "Globex": {"all_time": [line("Gamma")]}}
    act(admin, fetch(admin))
    # An admin adds a company by hand; a refresh from the source must not take it away.
    hand = admin.post("/api/admin/catalog/imports", json={
        "format": "csv", "content": HEADER + line("Alpha"), "company": "Hooli", "timeframe": "all_time",
        "license": "Typed in by the owner"}).json()
    act(admin, hand)

    github.sha, github.lists = "b" * 40, {"Initech": {"30_days": [], "all_time": [line("Alpha"), line("Beta")]}}
    staged = fetch(admin)
    assert staged["counts"]["removed"] == 2  # the old 30-day entry, and Globex
    assert act(admin, staged).status_code == 200
    assert listing(admin, "initech", "30_days") == {} and listing(admin, "globex") == {}
    assert set(listing(admin, "hooli")) == {"Alpha"}
    assert raw.problems.count_documents({}) == 3 and raw.associations.count_documents({"active": False}) == 2


def test_a_file_in_the_wrong_shape_retires_nothing(tmp_path):
    folder = tmp_path / "Initech"
    folder.mkdir()
    (folder / "5. All.csv").write_text("name,level\nAlpha,EASY\n")
    scopes: set = set()
    rows, errors = parse.parse_directory(str(tmp_path), scopes)
    assert rows == [] and scopes == set() and "missing column(s): title, difficulty" in errors[0]["message"]


def test_a_renamed_problem_stays_one_problem_and_keeps_its_history(admin, person, raw):
    def put(rows, **extra):
        body = {"format": "json", "content": json.dumps(rows), "company": "Initech", "timeframe": "all_time",
                "license": "Made up", **extra}
        staged = admin.post("/api/admin/catalog/imports", json=body).json()
        assert act(admin, staged).status_code == 200
        return staged

    old = {"id": 7, "title": "Old Name", "difficulty": "easy", "slug": "old-name", "frequency": 5}
    put([old])
    ada = person()
    pid = listing(ada, "initech")["Old Name"]["id"]
    ada.post(f"/questions/{pid}/solve", json={})

    staged = put([{**old, "title": "New Name", "slug": "new-name", "frequency": 9}])
    assert staged["counts"]["renamed"] == 1 and staged["counts"]["new_problems"] == 0 and staged["counts"]["removed"] == 0
    row = listing(ada, "initech")["New Name"]
    assert (row["id"], row["solved"], row["frequency"]) == (pid, True, 9)
    # A later source that only knows the new slug still finds the same problem.
    again = put([{"title": "New Name", "difficulty": "easy", "slug": "new-name", "frequency": 11}])
    assert again["counts"]["new_problems"] == 0 and raw.problems.count_documents({}) == 1


def test_an_admins_frequency_correction_survives_a_refresh(admin, raw, github, approved):
    github.lists = {"Initech": {"all_time": [line("Alpha", 50)]}}
    act(admin, fetch(admin))
    pid = str(raw.problems.find_one({})["_id"])
    assert admin.patch(f"/api/admin/questions/{pid}", json={"frequency": 99}).status_code == 200
    github.sha, github.lists = "b" * 40, {"Initech": {"all_time": [line("Alpha", 10)]}}
    act(admin, fetch(admin))
    assert raw.associations.find_one({})["frequency"] == 99


def test_older_data_or_a_mass_removal_needs_a_second_yes(admin, raw, github, approved):
    names = [f"Problem {n}" for n in range(20)]
    github.lists = {"Initech": {"all_time": [line(n) for n in names]}}
    act(admin, fetch(admin))
    github.sha, github.date, github.lists = "b" * 40, "2026-08-16", {"Initech": {"all_time": [line(names[0])]}}
    staged = fetch(admin)
    assert len(staged["warnings"]) == 2
    refused = act(admin, staged)
    assert refused.status_code == 409 and refused.json()["code"] == "needs_confirmation"
    assert raw.associations.count_documents({"active": True}) == 20
    assert act(admin, staged, confirm=True).status_code == 200
    assert raw.associations.count_documents({"active": True}) == 1


def test_new_questions_overlap_and_unique_totals(admin, person, raw, github, approved):
    github.lists = {"Initech": {"30_days": [line("Alpha")], "all_time": [line("Alpha"), line("Beta")]},
                    "Globex": {"all_time": [line("Alpha")]}}
    act(admin, fetch(admin))
    assert not any(r["new"] for r in listing(admin, "initech").values())  # a first load marks nothing

    github.sha = "b" * 40
    github.lists["Initech"] = {"30_days": [line("Beta")], "all_time": [line("Alpha"), line("Beta"), line("Gamma")]}
    act(admin, fetch(admin))
    ada = person()
    rows = listing(ada, "initech")
    assert {t for t, r in rows.items() if r["new"]} == {"Gamma"}  # Beta moving period is not new
    assert (rows["Alpha"]["companies"], rows["Beta"]["companies"]) == (2, 1)
    ada.post(f"/questions/{rows['Alpha']['id']}/solve", json={})
    company = ada.get("/companies/initech").json()
    assert (company["problems"], company["solved"], company["timeframes"]) == (3, 1, {"30_days": 1, "all_time": 3})


def test_a_refresh_and_its_rollback_leave_every_learner_record_alone(admin, person, raw, github, approved):
    github.lists = {"Initech": {"all_time": [line("Alpha"), line("Beta")]}}
    act(admin, fetch(admin))
    ada = person()
    alpha = listing(ada, "initech")["Alpha"]["id"]
    assert ada.post(f"/questions/{alpha}/solve", json={}).status_code == 200
    assert ada.post(f"/questions/{alpha}/hints/1/unlock", json={}).status_code == 200
    assert ada.post(f"/questions/{alpha}/chat", json={"message": "Where do I start?"}).status_code == 200
    assert ada.put(f"/questions/{alpha}/workspace", json={"base_version": 0, "code": "x = 1", "language": "python", "notes": "mine"}).status_code == 200

    kept = ["users", "user_questions", "hint_unlocks", "chat_messages", "tutor_sessions", "attempts", "workspaces", "code_snapshots", "attempt_events"]
    snapshot = lambda: {name: sorted((str(d) for d in raw[name].find({}, {"last_seen_at": 0, "updated_at": 0}))) for name in kept}
    before = snapshot()
    github.sha, github.lists = "b" * 40, {"Initech": {"all_time": [line("Gamma")]}}
    staged = fetch(admin)
    assert act(admin, staged, confirm=True).status_code == 200
    assert snapshot() == before
    assert ada.get(f"/questions/{alpha}").status_code == 200  # no longer listed, still readable
    assert act(admin, staged, "rollback").status_code == 200
    assert snapshot() == before and listing(ada, "initech")["Alpha"]["solved"] is True


def test_two_stored_imports_can_be_compared(admin, github, approved):
    github.lists = {"Initech": {"all_time": [line("Alpha", 50), line("Beta")]}}
    first = fetch(admin)
    act(admin, first)
    github.sha, github.lists = "b" * 40, {"Initech": {"all_time": [line("Alpha", 70), line("Gamma")]}}
    second = fetch(admin)
    changes = admin.get(f"/api/admin/catalog/imports/{first['import']['id']}/compare/{second['import']['id']}").json()["changes"]
    assert changes["problems"] == {"before": 2, "after": 2, "added": 1, "removed": 1} and changes["frequency_changed"] == 1


def test_only_recent_imports_keep_what_rollback_needs(admin, raw, github, approved):
    staged = []
    for n in range(5):
        github.sha, github.lists = f"{n}" * 40, {"Initech": {"all_time": [line("Alpha", 10 + n)]}}
        staged.append(fetch(admin))
        assert act(admin, staged[-1]).status_code == 200
    assert len({e["snapshot_id"] for e in raw.catalog_undo.find()}) == imports.KEEP_UNDO
    for done in reversed(staged[2:]):
        assert act(admin, done, "rollback").status_code == 200
    assert act(admin, staged[1], "rollback").status_code == 409  # pruned
    assert raw.dataset_snapshots.count_documents({}) == 5  # the history stays


def test_update_checks_are_remembered_for_a_day(admin, github, approved, outside):
    first = admin.get("/api/admin/catalog/sources").json()["sources"][0]
    assert first["update_available"] is True and first["latest_date"] == "2026-12-20"
    admin.get("/api/admin/catalog/sources")
    assert outside.count("api.github.com") == 1 and "codeload.github.com" not in outside


def test_the_command_line_reports_compares_imports_and_rolls_back(raw, run, tmp_path):
    path = checkout(tmp_path / "data", {"Initech": {"all_time": [line("Alpha"), line("Beta")]}})
    go = lambda *argv: run(lambda: cli.run(cli.arguments(list(argv))))
    assert go("diff", path, "--complete")["added"] == 2 and raw.problems.count_documents({}) == 0
    assert go("import", path, "--licence", "Made up", "--date", "2026-12-20", "--complete")["status"] == "pending"
    done = go("import", path, "--licence", "Made up", "--date", "2026-12-20", "--complete", "--apply")
    assert done["status"] == "active"
    report = go("report")
    assert (report["companies"], report["problems"], report["company_problem_pairs"]) == (1, 2, 2)
    assert report["duplicates"]["entries_pointing_nowhere"] == 0
    assert go("rollback", done["import"])["status"] == "rolled_back" and raw.problems.count_documents({}) == 0


def test_the_command_line_will_not_write_to_production_by_accident(monkeypatch, capsys):
    monkeypatch.setattr(get_settings(), "app_env", "production")
    assert cli.main(["rollback", str(ObjectId())]) == 2
    assert "--production" in capsys.readouterr().err
