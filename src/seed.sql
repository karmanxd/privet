INSERT INTO roads(code,route) VALUES('М-1','Брест — Минск'),('М-3','Минск — Витебск'),('М-5','Минск — Гомель');
INSERT INTO engineers(name) VALUES('Коваль И. А.'),('Дубовик Н. В.');
INSERT INTO devices(serial) VALUES('FWD-BY-01'),('FWD-BY-02');
WITH RECURSIVE n(i) AS (VALUES(0) UNION ALL SELECT i+1 FROM n WHERE i<11)
INSERT INTO points(road_id,meter,lane) SELECT 1+i%3,25000+500*(i/3),1 FROM n;
WITH RECURSIVE n(i) AS (VALUES(0) UNION ALL SELECT i+1 FROM n WHERE i<49)
INSERT INTO surveys(point_id,engineer_id,device_id,opened)
SELECT 1+i%10,1+i%2,1+i%2,date('2026-05-01','+'||((i/10)*7)||' days') FROM n;
INSERT INTO readings SELECT id,50,12+id%10,240+id%6*55,150+id%6*20,90+id%6*10 FROM surveys WHERE id<=44;
UPDATE surveys SET state='Закрыто',closed=date(opened,'+1 day') WHERE id<=38;
