"""Настольное рабочее место инженера FWD."""

import csv, sys, sqlite3
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QDialog,
    QLabel,
    QLineEdit,
    QComboBox,
    QTableWidget,
    QTableWidgetItem,
    QAbstractItemView,
    QHeaderView,
    QPushButton,
    QFormLayout,
    QVBoxLayout,
    QHBoxLayout,
    QMessageBox,
    QFileDialog,
    QDateEdit,
    QSpinBox,
    QTabWidget,
)
from PySide6.QtCore import QDate, Qt
import db

STYLE = """
QWidget{background:#f2f6f9;color:#16344b;font:14px Arial}
QLabel#title{font:bold 23px Arial}
QPushButton,QLineEdit,QComboBox,QSpinBox,QDateEdit{padding:8px;border:1px solid #c5d3df;border-radius:5px;background:white}
QPushButton{font-weight:bold} QPushButton#primary{background:#006c68;color:white;border:1px solid #006c68}
QPushButton:hover{border-color:#008b86}
QTableWidget{background:white;alternate-background-color:#eff6fa;selection-background-color:#bce6e3;selection-color:#102c40;border:1px solid #d5e0e7}
QHeaderView::section{background:#1b405b;color:white;padding:10px;border:none;font-weight:bold}
QTabBar::tab{padding:10px 24px} QTabBar::tab:selected{color:#006c68;font-weight:bold;background:#d6eeeb}
QTabWidget::pane{border:0}
"""
REPORTS = ["Открытые работы", "Сводка по дорогам", "Повторная проверка"]
HEADERS = [
    "Открытие|Дорога|Метр|Полоса|Инженер|Установка|Статус",
    "Дорога|кН|Число|D0 ср., мкм|BLI ср., мкм|MLI ср., мкм|BLI макс., мкм",
    "Дорога|Метр|Полоса|Открытие|Инженер|кН|BLI, мкм|MLI, мкм",
]


def title(text):
    w = QLabel(text)
    w.setObjectName("title")
    return w


def button(text, action, primary=False):
    w = QPushButton(text)
    if primary:
        w.setObjectName("primary")

    def run():
        try:
            action()
        except (ValueError, OSError, sqlite3.Error) as e:
            QMessageBox.warning(w, "Проверьте данные", db.explain(e))

    w.clicked.connect(run)
    return w


def bar(layout, *items):
    row = QHBoxLayout()
    layout.addLayout(row)
    for item in items:
        if item is None:
            row.addStretch()
        else:
            row.addWidget(QLabel(item) if isinstance(item, str) else item)


def combo(items):
    w = QComboBox()
    for item in items:
        w.addItem(item)
    return w


def date(value=None):
    w = QDateEdit()
    w.setCalendarPopup(True)
    w.setDisplayFormat("dd.MM.yyyy")
    w.setDate(QDate.fromString(value, "yyyy-MM-dd") if value else QDate.currentDate())
    return w


def spin(a, b, val):
    w = QSpinBox()
    w.setRange(a, b)
    w.setValue(val)
    return w


def table(layout):
    t = QTableWidget()
    t.setShowGrid(False)
    t.setAlternatingRowColors(True)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.verticalHeader().hide()
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    layout.addWidget(t)
    return t


def fill(t, headers, rows):
    t.clearSpans()
    names = headers.split("|")
    t.setRowCount(0)
    t.setColumnCount(len(names))
    t.setHorizontalHeaderLabels(names)
    t.setRowCount(len(rows))
    for i, r in enumerate(rows):
        for j, v in enumerate(r):
            w = QTableWidgetItem("—" if v is None else str(v))
            w.setTextAlignment(Qt.AlignCenter)
            t.setItem(i, j, w)
    if not rows:
        t.setRowCount(1)
        t.setSpan(0, 0, 1, len(names))
        t.setItem(0, 0, QTableWidgetItem("  Нет данных по выбранным условиям"))


def selected(t, rows):
    if not rows or t.currentRow() < 0:
        raise ValueError("Выберите строку в таблице.")
    return rows[t.currentRow()]


class Form(QDialog):
    def __init__(self, parent, name, fields, save):
        super().__init__(parent)
        self.setWindowTitle(name)
        self.setMinimumWidth(440)
        self.save = save
        self.inputs = []
        l = QVBoxLayout(self)
        l.addWidget(title(name))
        f = QFormLayout()
        l.addLayout(f)
        for label, w in fields:
            self.inputs.append(w)
            f.addRow(label, w)
        self.msg = QLabel()
        self.msg.setStyleSheet("color:#af3719")
        self.msg.setWordWrap(True)
        l.addWidget(self.msg)
        bar(
            l,
            button("Отмена", self.reject),
            button("Войти" if name == "Вход в АРМ" else "Сохранить", self.submit, True),
        )
        self.findChildren(QPushButton)[-1].setDefault(True)

    def submit(self):
        try:
            values = []
            for w in self.inputs:
                if isinstance(w, QDateEdit):
                    v = w.date().toString("yyyy-MM-dd")
                elif isinstance(w, QSpinBox):
                    v = w.value()
                elif isinstance(w, QComboBox):
                    v = w.currentData()
                else:
                    v = w.text()
                if v is None or v == "":
                    raise ValueError("Заполните все поля.")
                values.append(v)
            self.save(*values)
        except (sqlite3.Error, ValueError) as e:
            self.msg.setText(db.explain(e))
            return
        self.accept()


class Window(QWidget):
    def __init__(self, c, identity):
        super().__init__()
        self.c = c
        self.director = identity == "Директор"
        self.switch = False
        self.setWindowTitle("FWD • Оценка состояния покрытия")
        self.resize(1240, 670)
        l = QVBoxLayout(self)
        l.setContentsMargins(18, 16, 18, 14)
        bar(
            l,
            title("FWD   /   Обследования покрытия"),
            None,
            identity,
            button("Сменить пользователя", self.logout),
        )
        self.tabs = QTabWidget()
        l.addWidget(self.tabs)

        def page(name):
            w = QWidget()
            self.tabs.addTab(w, name)
            return QVBoxLayout(w)

        j = page("Журнал")
        self.search = QLineEdit()
        self.search.setPlaceholderText("Код, маршрут или инженер")
        self.state = combo(["Все статусы"] + db.STATES)
        self.road = combo(
            ["Все дороги"] + [r[0] for r in c.execute("SELECT code FROM roads ORDER BY code")]
        )
        self.sort = combo(["Сначала новые", "По убыванию BLI", "По дороге и метру"])
        bar(j, self.search, self.state, self.road, self.sort, button("Сбросить", self.reset))
        self.grid = table(j)
        self.grid.doubleClicked.connect(lambda: self.detail() if self.rows else None)
        self.count = QLabel()
        bar(
            j,
            self.count,
            None,
            button("Протокол", self.detail),
            button("Изменить план", lambda: self.plan(True)),
            button("Ввести прогибы", self.measure),
            button("Закрыть работу", self.finish),
            button("+ План", self.plan, True),
        )
        q = page("Точки")
        self.find_point = QLineEdit()
        self.find_point.setPlaceholderText("Маршрут или код дороги")
        self.free = combo(["Все точки", "Без обследований во всей базе"])
        bar(
            q,
            self.find_point,
            self.free,
            None,
            "Доступ к справочнику • " + ("редактирование" if self.director else "чтение"),
        )
        self.pg = table(q)
        if self.director:
            bar(
                q,
                None,
                button("Удалить", self.remove),
                button("Изменить", lambda: self.point(True)),
                button("+ Точка", self.point, True),
            )
        r = page("Отчёты")
        self.kind = combo(REPORTS)
        self.start = date("2026-05-01")
        self.end = date("2026-05-31")
        self.arg = spin(0, 10000, 230)
        self.load = spin(1, 300, 50)
        self.minimum = spin(1, 10000, 1)
        self.labels = [QLabel(s) for s in ["BLI от, мкм", "кН", "Мин. число"]]
        bar(
            r,
            self.kind,
            "С",
            self.start,
            "по",
            self.end,
            self.labels[0],
            self.arg,
            self.labels[1],
            self.load,
            self.labels[2],
            self.minimum,
            None,
            button("CSV", self.export, True),
        )
        self.rt = table(r)
        self.total = QLabel()
        r.addWidget(self.total)
        l.addWidget(
            QLabel(
                "Учебная база Беларуси   •   Прогибы в мкм   •   Порог BLI задаётся для отбора точек и не является нормативом."
            )
        )
        for w in (self.state, self.road, self.sort, self.free, self.kind):
            w.currentIndexChanged.connect(self.refresh)
        self.find_point.textChanged.connect(self.refresh)
        self.search.textChanged.connect(self.refresh)
        self.tabs.currentChanged.connect(self.refresh)
        for w in (self.start, self.end):
            w.dateChanged.connect(self.refresh)
        for w in (self.arg, self.load, self.minimum):
            w.valueChanged.connect(self.refresh)
        self.refresh()

    def reset(self):
        self.search.clear()
        for w in (self.state, self.road, self.sort):
            w.setCurrentIndex(0)
        self.refresh()

    def refresh(self, *args):
        try:
            i = self.tabs.currentIndex()
            if i == 0:
                self.rows = db.journal(
                    self.c,
                    self.search.text().strip(),
                    self.state.currentText() if self.state.currentIndex() else "",
                    self.road.currentText() if self.road.currentIndex() else "",
                    self.sort.currentIndex(),
                )
                fill(
                    self.grid,
                    "Дата|Дорога|Метр|Полоса|Инженер|Статус|кН|D0|D300|D600|BLI|MLI",
                    [
                        [
                            x[k]
                            for k in "opened code meter lane name state load_kn d0 d300 d600 bli mli".split()
                        ]
                        for x in self.rows
                    ],
                )
                for n in (0, 4, 5):
                    self.grid.horizontalHeader().setSectionResizeMode(
                        n, QHeaderView.ResizeToContents
                    )
                counts = dict(
                    self.c.execute("SELECT state,count(*) FROM journal GROUP BY state")
                )
                self.count.setText(
                    f"Выбрано {len(self.rows)}   /   Всего в плане {counts.get('План',0)}"
                )
            elif i == 1:
                self.pts = db.points(
                    self.c, self.free.currentIndex(), self.find_point.text().strip()
                )
                fill(self.pg, "Дорога|Маршрут|Метр|Полоса", [x[1:5] for x in self.pts])
            else:
                self.report()
        except sqlite3.Error as e:
            QMessageBox.warning(self, "База недоступна", db.explain(e))

    def row(self):
        return selected(self.grid, self.rows)

    def pick(self, sql, current=None):
        w = QComboBox()
        for k, v in self.c.execute(sql):
            w.addItem(v, k)
        if current is not None:
            w.setCurrentIndex(w.findData(current))
        return w

    def plan(self, edit=False):
        x = dict(self.row()) if edit else {}
        if edit and x["state"] != "План":
            raise ValueError("Изменить можно только план.")
        fields = [
            (
                "Точка",
                self.pick(
                    """SELECT p.id,printf('%s · %d м · полоса %d',r.code,meter,lane) FROM points p JOIN roads r ON p.road_id=r.id ORDER BY code,meter,lane""",
                    x.get("point_id"),
                ),
            ),
            ("Инженер", self.pick("SELECT id,name FROM engineers", x.get("engineer_id"))),
            ("Установка", self.pick("SELECT id,serial FROM devices", x.get("device_id"))),
            ("Открытие", date(x.get("opened"))),
        ]

        def save(*args):
            with self.c:
                if edit:
                    self.c.execute(
                        "UPDATE surveys SET point_id=?,engineer_id=?,device_id=?,opened=? WHERE id=? AND state='План'",
                        (*args, x["id"]),
                    )
                else:
                    self.c.execute(
                        "INSERT INTO surveys(point_id,engineer_id,device_id,opened) VALUES(?,?,?,?)",
                        args,
                    )

        if Form(self, "План обследования", fields, save).exec():
            self.reset()

    def measure(self):
        x = self.row()
        if x["state"] == "Закрыто":
            raise ValueError("Закрытый протокол доступен только для чтения.")
        fields = [
            ("Нагрузка, кН", spin(1, 300, x["load_kn"] or 50)),
            ("Покрытие, °C", spin(-50, 80, x["temp_c"] if x["temp_c"] is not None else 20)),
        ]
        for k in ["d0", "d300", "d600"]:
            fields.append((k.upper() + ", мкм", QLineEdit("" if x[k] is None else str(x[k]))))

        def save(load, temp, *vals):
            if not all(v.isdecimal() and len(v) <= 5 for v in vals):
                raise ValueError("Укажите целые прогибы от 0 до 10 000 мкм.")
            db.measure(self.c, x["id"], [load, temp, *map(int, vals)])

        if Form(self, f"{x['code']} · {x['meter']} м · прогибы", fields, save).exec():
            self.refresh()

    def finish(self):
        x = self.row()
        if x["state"] != "Измерено":
            raise ValueError("Выберите работу в состоянии «Измерено».")
        if Form(
            self,
            "Закрытие без дальнейших правок",
            [("Дата закрытия", date())],
            lambda day: db.close_survey(self.c, x["id"], day),
        ).exec():
            self.refresh()

    def detail(self):
        x = self.row()
        d = QDialog(self)
        d.setWindowTitle("Протокол FWD")
        d.resize(570, 425)
        l = QVBoxLayout(d)
        l.addWidget(title(f"{x['code']}   ·   {x['meter']} м   ·   полоса {x['lane']}"))
        l.addWidget(
            QLabel(
                f"{x['route']}   /   {x['name']}   /   {x['serial']}\n{x['state']}   •   {x['opened']}  —  {x['closed'] or 'открыто'}"
            )
        )
        if x["d0"] is not None:
            l.addWidget(
                QLabel(
                    f"{x['load_kn']} кН   •   {x['temp_c']} °C\nBLI = {x['d0']} − {x['d300']} = {x['bli']} мкм\nMLI = {x['d300']} − {x['d600']} = {x['mli']} мкм"
                )
            )
        t = table(l)
        fill(
            t,
            "История, UTC|Событие",
            self.c.execute(
                "SELECT stamp,action FROM events JOIN journal j ON j.id=events.survey_id WHERE j.id=? ORDER BY events.id",
                (x["id"],),
            ).fetchall(),
        )
        t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        t.resizeRowsToContents()
        l.addWidget(button("Закрыть", d.accept))
        d.exec()

    def point(self, edit=False):
        x = dict(selected(self.pg, self.pts)) if edit else {}

        def save(*args):
            with self.c:
                if edit:
                    self.c.execute(
                        "UPDATE points SET road_id=?,meter=?,lane=? WHERE id=?",
                        (*args, x["id"]),
                    )
                else:
                    self.c.execute("INSERT INTO points(road_id,meter,lane) VALUES(?,?,?)", args)

        if Form(
            self,
            "Точка испытания",
            [
                (
                    "Дорога",
                    self.pick("SELECT id,code||' · '||route FROM roads", x.get("road_id")),
                ),
                ("Метр", spin(0, 999999, x.get("meter", 0))),
                ("Полоса", spin(1, 6, x.get("lane", 1))),
            ],
            save,
        ).exec():
            self.refresh()

    def remove(self):
        x = selected(self.pg, self.pts)
        if (
            QMessageBox.question(
                self, "Удаление", f"Удалить {x['code']}, {x['meter']} м, полоса {x['lane']}?"
            )
            == QMessageBox.Yes
        ):
            with self.c:
                self.c.execute("DELETE FROM points WHERE id=?", (x["id"],))
            self.refresh()

    def report(self):
        i = self.kind.currentIndex()
        for w in (self.arg, self.load, *self.labels[:2]):
            w.setVisible(i == 2)
        for w in (self.minimum, self.labels[2]):
            w.setVisible(i == 1)
        a, b = [w.date().toString("yyyy-MM-dd") for w in (self.start, self.end)]
        arg = self.minimum.value() if i == 1 else self.arg.value()
        self.params = (
            f"Открытие с {a} по {b}"
            + ["", f", минимум {arg} в группе", f", BLI ≥ {arg} мкм, {self.load.value()} кН"][i]
        )
        self.data = []
        try:
            self.data = db.report(self.c, i, a, b, arg, self.load.value())
            msg = "Строк  " + str(len(self.data))
        except ValueError as e:
            msg = str(e)
        self.rt.clearSpans()
        fill(self.rt, HEADERS[i], self.data)
        self.total.setText(msg)

    def export(self):
        self.report()
        if not self.data:
            raise ValueError("Нет строк для экспорта. Проверьте период и условия.")
        name = QFileDialog.getSaveFileName(self, "Сохранить", "FWD.csv", "CSV (*.csv)")[0]
        if not name:
            return
        if not name.lower().endswith(".csv"):
            name += ".csv"
        with open(name, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow([self.kind.currentText(), self.params])
            writer.writerow(HEADERS[self.kind.currentIndex()].split("|"))
            writer.writerows(self.data)

    def logout(self):
        self.switch = True
        self.close()


def main():
    a = QApplication(sys.argv)
    a.setStyle("Fusion")
    a.setStyleSheet(STYLE)
    while True:
        try:
            c = db.connect()
        except sqlite3.Error as e:
            QMessageBox.critical(None, "База недоступна", db.explain(e))
            return
        try:

            def submit(user, pwd):
                dialog.identity = db.login(c, user, pwd)

            pwd = QLineEdit()
            pwd.setEchoMode(QLineEdit.Password)
            dialog = Form(None, "Вход в АРМ", [("Логин", QLineEdit()), ("Пароль", pwd)], submit)
            if not dialog.exec():
                return
            w = Window(c, dialog.identity)
            w.show()
            a.exec()
            if not w.switch:
                return
        finally:
            c.close()


if __name__ == "__main__":
    main()
