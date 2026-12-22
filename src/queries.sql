-- Каталог запросов для просмотра. Значения ? передаются из приложения.
-- Q1 Журнал, поиск по маршруту, имени или коду. Функция fold зарегистрирована в db.py.
SELECT * FROM journal
WHERE (instr(fold(route),fold(?)) OR instr(fold(name),fold(?)) OR instr(fold(code),fold(?)))
AND (?='' OR state=?) AND (?='' OR code=?) ORDER BY opened DESC,id DESC;
-- Q2 Открытые задания за период
SELECT opened,code,meter,lane,name,serial,state FROM journal
WHERE state<>'Закрыто' AND opened BETWEEN ? AND ? ORDER BY opened,code,meter;
-- Q3 Содержимое представления journal
SELECT s.*,r.code,r.route,p.meter,p.lane,e.name,d.serial,m.load_kn,m.temp_c,m.d0,m.d300,m.d600,
 m.d0-m.d300 AS bli,m.d300-m.d600 AS mli
FROM surveys s JOIN points p ON p.id=s.point_id JOIN roads r ON r.id=p.road_id
JOIN engineers e ON e.id=s.engineer_id JOIN devices d ON d.id=s.device_id
LEFT JOIN readings m ON m.survey_id=s.id;
-- Q4 Выбор места при добавлении плана
SELECT p.id,printf('%s · %d м · полоса %d',r.code,meter,lane)
FROM points p JOIN roads r ON p.road_id=r.id ORDER BY code,meter,lane;
-- Q5 Время и описание событий выбранного протокола
SELECT stamp,action FROM events JOIN journal j ON j.id=events.survey_id WHERE j.id=? ORDER BY events.id;
-- Q6 Число работ по состояниям, внизу журнала используется группа «План»
SELECT state,count(*) FROM journal GROUP BY state;
-- Q7 Отчёт по закрытым работам за период с минимальным числом строк
SELECT code,load_kn,count(*),round(avg(d0),1),round(avg(bli),1),round(avg(mli),1),max(bli)
FROM journal WHERE state='Закрыто' AND opened BETWEEN ? AND ?
GROUP BY code,load_kn HAVING count(*)>=? ORDER BY code,load_kn;
-- Q8 Отчёт для повторной проверки за период, порог и нагрузка
WITH results AS (SELECT * FROM journal WHERE state='Закрыто' AND opened BETWEEN ? AND ?)
SELECT code,meter,lane,opened,name,load_kn,bli,mli FROM results
WHERE bli>=? AND load_kn=? ORDER BY bli DESC,opened,code,meter;
-- Q9 Справочник точек, фрагмент строки дважды, флаг свободных точек 0/1
SELECT p.id,r.code,r.route,p.meter,p.lane,p.road_id FROM points p
JOIN roads r ON r.id=p.road_id WHERE (instr(fold(r.code),fold(?)) OR instr(fold(r.route),fold(?)))
AND (?=0 OR NOT EXISTS (SELECT 1 FROM surveys s WHERE s.point_id=p.id)) ORDER BY r.code,p.meter,p.lane;
-- Q10 Создание плана из журнала
INSERT INTO surveys(point_id,engineer_id,device_id,opened) VALUES(?,?,?,?);
-- Q11 Закрытие измеренного обследования
UPDATE surveys SET state='Закрыто',closed=? WHERE id=? AND state='Измерено';
-- Q12 Удаление свободной точки директором
DELETE FROM points WHERE id=?;
