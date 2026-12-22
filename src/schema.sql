PRAGMA foreign_keys=ON;
CREATE TABLE roads(
 id INTEGER PRIMARY KEY,
 code TEXT UNIQUE NOT NULL CHECK(length(trim(code)) BETWEEN 1 AND 12),
 route TEXT NOT NULL CHECK(length(trim(route)) BETWEEN 1 AND 100)
) STRICT;
CREATE TABLE points(
 id INTEGER PRIMARY KEY,
 road_id INTEGER NOT NULL REFERENCES roads ON DELETE RESTRICT,
 meter INTEGER NOT NULL CHECK(meter BETWEEN 0 AND 999999),
 lane INTEGER NOT NULL CHECK(lane BETWEEN 1 AND 6),
 UNIQUE(road_id,meter,lane)
) STRICT;
CREATE TABLE engineers(
 id INTEGER PRIMARY KEY,
 name TEXT NOT NULL UNIQUE CHECK(length(trim(name)) BETWEEN 1 AND 80)
) STRICT;
CREATE TABLE devices(
 id INTEGER PRIMARY KEY,
 serial TEXT NOT NULL UNIQUE CHECK(length(trim(serial)) BETWEEN 1 AND 30)
) STRICT;
CREATE TABLE accounts(
 login TEXT PRIMARY KEY,
 engineer_id INTEGER UNIQUE REFERENCES engineers ON DELETE RESTRICT,
 salt BLOB NOT NULL,
 digest BLOB NOT NULL,
 CHECK((login='director')=(engineer_id IS NULL))
) STRICT;
CREATE TABLE surveys(
 id INTEGER PRIMARY KEY,
 point_id INTEGER NOT NULL REFERENCES points ON DELETE RESTRICT,
 engineer_id INTEGER NOT NULL REFERENCES engineers ON DELETE RESTRICT,
 device_id INTEGER NOT NULL REFERENCES devices ON DELETE RESTRICT,
 opened TEXT NOT NULL CHECK(date(opened,'+0 days') IS opened),
 state TEXT NOT NULL DEFAULT 'План' CHECK(state IN ('План','Измерено','Закрыто')),
 closed TEXT CHECK(closed IS NULL OR (date(closed,'+0 days') IS closed AND closed>=opened)),
 CHECK((state='Закрыто')=(closed IS NOT NULL)),
 UNIQUE(point_id,opened)
) STRICT;
CREATE TABLE readings(
 survey_id INTEGER PRIMARY KEY REFERENCES surveys ON DELETE RESTRICT,
 load_kn INTEGER NOT NULL CHECK(load_kn BETWEEN 1 AND 300),
 temp_c INTEGER NOT NULL CHECK(temp_c BETWEEN -50 AND 80),
 d0 INTEGER NOT NULL CHECK(d0 BETWEEN 0 AND 10000),
 d300 INTEGER NOT NULL CHECK(d300 BETWEEN 0 AND d0),
 d600 INTEGER NOT NULL CHECK(d600 BETWEEN 0 AND d300)
) STRICT;
CREATE TABLE events(
 id INTEGER PRIMARY KEY,
 survey_id INTEGER NOT NULL REFERENCES surveys ON DELETE RESTRICT,
 action TEXT NOT NULL,
 stamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
) STRICT;
CREATE INDEX ix_period ON surveys(opened,state);
CREATE INDEX ix_history ON events(survey_id,id);
CREATE TRIGGER start_state BEFORE INSERT ON surveys WHEN NEW.state<>'План'
BEGIN SELECT RAISE(ABORT,'Начните с плана.'); END;
CREATE TRIGGER protect BEFORE UPDATE ON surveys
WHEN OLD.state='Закрыто' OR NEW.state<>OLD.state AND NOT
 ((OLD.state='План' AND NEW.state='Измерено' AND EXISTS(SELECT 1 FROM readings WHERE survey_id=OLD.id))
 OR (OLD.state='Измерено' AND NEW.state='Закрыто'))
 OR OLD.state='Измерено' AND (OLD.point_id<>NEW.point_id OR OLD.opened<>NEW.opened
 OR OLD.device_id<>NEW.device_id OR OLD.engineer_id<>NEW.engineer_id)
BEGIN SELECT RAISE(ABORT,'Недопустимый переход или изменение завершённой записи.'); END;
CREATE TRIGGER add_event AFTER INSERT ON surveys
BEGIN INSERT INTO events(survey_id,action) VALUES(NEW.id,NEW.state); END;
CREATE TRIGGER update_event AFTER UPDATE ON surveys
BEGIN INSERT INTO events(survey_id,action) VALUES(NEW.id,CASE WHEN OLD.state=NEW.state THEN 'Изменён план' ELSE NEW.state END); END;
CREATE TRIGGER measure AFTER INSERT ON readings
BEGIN UPDATE surveys SET state='Измерено' WHERE id=NEW.survey_id; END;
CREATE TRIGGER edit_reading BEFORE UPDATE ON readings
WHEN NEW.survey_id<>OLD.survey_id OR (SELECT state FROM surveys WHERE id=OLD.survey_id)<>'Измерено'
BEGIN SELECT RAISE(ABORT,'Закрытый протокол изменять нельзя.'); END;
CREATE TRIGGER changed AFTER UPDATE ON readings
BEGIN INSERT INTO events(survey_id,action) VALUES(OLD.survey_id,printf('До изменения: %d кН, %d °C, %d / %d / %d мкм',OLD.load_kn,OLD.temp_c,OLD.d0,OLD.d300,OLD.d600)); END;
CREATE TRIGGER keep_reading BEFORE DELETE ON readings BEGIN SELECT RAISE(ABORT,'Измерение защищено.'); END;
CREATE TRIGGER keep_event BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT,'История защищена.'); END;
CREATE TRIGGER fix_event BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'История защищена.'); END;
CREATE TRIGGER fix_point BEFORE UPDATE ON points WHEN EXISTS(SELECT 1 FROM surveys WHERE point_id=OLD.id)
BEGIN SELECT RAISE(ABORT,'Точка уже используется. Создайте другую точку.'); END;
CREATE VIEW journal AS
SELECT s.*,r.code,r.route,p.meter,p.lane,e.name,d.serial,m.load_kn,m.temp_c,m.d0,m.d300,m.d600,
 m.d0-m.d300 AS bli,m.d300-m.d600 AS mli
FROM surveys s JOIN points p ON p.id=s.point_id JOIN roads r ON r.id=p.road_id
JOIN engineers e ON e.id=s.engineer_id JOIN devices d ON d.id=s.device_id
LEFT JOIN readings m ON m.survey_id=s.id;
