-- Выполняется один раз при первом запуске контейнера PostgreSQL.
-- btree_gist нужен для ограничения исключения броней (нельзя забронировать занятое место).
CREATE EXTENSION IF NOT EXISTS btree_gist;
