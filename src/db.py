"""Регистрация обследований и выборки SQLite."""

from pathlib import Path
import sqlite3, hashlib, hmac, secrets

ROOT = Path(__file__).resolve().parent
DB = ROOT / "fwd.db"
STATES = ["План", "Измерено", "Закрыто"]


def digest(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600000)


def connect(path=DB):
    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.create_function("fold", 1, lambda s: s.casefold())
    try:
        if not c.execute("SELECT 1 FROM sqlite_master WHERE name='surveys'").fetchone():
            c.executescript(
                "BEGIN;\n"
                + (ROOT / "schema.sql").read_text(encoding="utf8")
                + "\n"
                + (ROOT / "seed.sql").read_text(encoding="utf8")
            )
        if not c.execute("SELECT 1 FROM accounts").fetchone():
            for login, key in [("director", None), ("eng1", 1), ("eng2", 2)]:
                salt = secrets.token_bytes(16)
                c.execute(
                    "INSERT INTO accounts VALUES(?,?,?,?)",
                    (login, key, salt, digest(login + "-FWD", salt)),
                )
        c.commit()
        return c
    except Exception:
        c.close()
        raise


def login(c, user, password):
    row = c.execute("SELECT * FROM accounts WHERE login=?", (user,)).fetchone()
    if not row or not hmac.compare_digest(row["digest"], digest(password, row["salt"])):
        raise ValueError("Неверный логин или пароль.")
    key = row["engineer_id"]
    if key is None:
        return "Директор"
    c.create_function("employee", 0, lambda: key)
    c.execute(
        "CREATE TEMP VIEW journal AS SELECT * FROM main.journal WHERE engineer_id=employee()"
    )
    c.execute("CREATE TEMP VIEW engineers AS SELECT * FROM main.engineers WHERE id=employee()")
    for table in (
        "surveys",
        "readings",
        "points",
        "roads",
        "devices",
        "engineers",
        "accounts",
        "events",
    ):
        for op in ("INSERT", "UPDATE", "DELETE"):
            condition = "1"
            if table == "surveys":
                condition = " OR ".join(
                    f"{v}.engineer_id<>employee()"
                    for v in (
                        ["NEW"]
                        if op == "INSERT"
                        else ["OLD"] if op == "DELETE" else ["OLD", "NEW"]
                    )
                )
            if table in ("readings", "events"):
                condition = (
                    "OLD" if op == "DELETE" else "NEW"
                ) + ".survey_id NOT IN (SELECT id FROM journal)"
            c.execute(f"""CREATE TEMP TRIGGER guard_{table}_{op} BEFORE {op} ON main.{table}
   WHEN {condition} BEGIN SELECT RAISE(ABORT,'Нет доступа к этой записи.'); END""")
    return c.execute("SELECT name FROM engineers").fetchone()[0]


def measure(c, key, values):
    with c:
        if not c.execute("SELECT 1 FROM journal WHERE id=?", (key,)).fetchone():
            raise ValueError("Обследование недоступно.")
        c.execute(
            """INSERT INTO readings VALUES(?,?,?,?,?,?) ON CONFLICT(survey_id) DO UPDATE SET
   load_kn=excluded.load_kn,temp_c=excluded.temp_c,d0=excluded.d0,d300=excluded.d300,d600=excluded.d600""",
            (key, *values),
        )


def close_survey(c, key, day):
    with c:
        if not c.execute(
            "UPDATE surveys SET state='Закрыто',closed=? WHERE id=? AND state='Измерено'",
            (day, key),
        ).rowcount:
            raise ValueError("Закрыть можно только измеренное обследование.")


QUERIES = [
    """SELECT opened,code,meter,lane,name,serial,state FROM journal
WHERE state<>'Закрыто' AND opened BETWEEN ? AND ? ORDER BY opened,code,meter""",
    """SELECT code,load_kn,count(*),round(avg(d0),1),round(avg(bli),1),round(avg(mli),1),max(bli)
FROM journal WHERE state='Закрыто' AND opened BETWEEN ? AND ?
GROUP BY code,load_kn HAVING count(*)>=? ORDER BY code,load_kn""",
    """WITH results AS (SELECT * FROM journal WHERE state='Закрыто' AND opened BETWEEN ? AND ?)
SELECT code,meter,lane,opened,name,load_kn,bli,mli FROM results
WHERE bli>=? AND load_kn=? ORDER BY bli DESC,opened,code,meter""",
]


def report(c, i, start, end, arg=1, load=50):
    if start > end:
        raise ValueError("Конец периода раньше начала.")
    return c.execute(QUERIES[i], (start, end, arg, load)[: 2 + i]).fetchall()


def explain(e):
    s = str(e)
    for token, msg in [
        ("FOREIGN KEY", "Точка используется в обследовании или ссылка не существует."),
        ("UNIQUE", "Такое сочетание реквизитов уже есть."),
        ("CHECK", "Проверьте даты, диапазоны и порядок D0 ≥ D300 ≥ D600 ≥ 0."),
        ("locked", "База занята. Повторите позже."),
        ("readonly", "Нет права записи в каталог базы."),
        ("unable to open", "Проверьте доступ к каталогу базы."),
    ]:
        if token in s:
            return msg
    return s


def journal(c, text="", state="", road="", order=0):
    sort = ["opened DESC,id DESC", "bli DESC,id", "code,meter,lane,opened"][order]
    return c.execute(
        """SELECT * FROM journal WHERE
 (instr(fold(route),fold(?)) OR instr(fold(name),fold(?)) OR instr(fold(code),fold(?)))
 AND (?='' OR state=?) AND (?='' OR code=?) ORDER BY """ + sort,
        (text, text, text, state, state, road, road),
    ).fetchall()


def points(c, free=False, text=""):
    return c.execute(
        """SELECT p.id,r.code,r.route,p.meter,p.lane,p.road_id FROM points p
 JOIN roads r ON r.id=p.road_id WHERE (instr(fold(r.code),fold(?)) OR instr(fold(r.route),fold(?))) AND (?=0 OR NOT EXISTS
 (SELECT 1 FROM surveys s WHERE s.point_id=p.id)) ORDER BY r.code,p.meter,p.lane""",
        (text, text, free),
    ).fetchall()
