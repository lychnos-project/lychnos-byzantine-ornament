# Lychnos · Λύχνος

> «Никто, зажёгши свечу, не ставит её под кровать, а ставит на подсвечник» (Лк 8:16).

Библиотека подлинного византийского орнамента для православных изданий и сайтов: заставки, полосы, бордюры, буквицы, концовки из греческих рукописей XI–XIII веков (Vat. gr. 1156, 1162, 1208; BnF gr. 1208) и мозаичный стиль по мозаикам Равенны (V в.). Орнаменты не перерисованы: это расчищенные сканы подлинников, краски и золото освежены так, как они выглядели вскоре после написания.

*A library of authentic Byzantine ornament for Orthodox print and web, restored (not redrawn) from Greek manuscripts of the 11th–13th c. and from the Ravenna mosaics, plus a Claude skill that uses it.*

## Что здесь

- `gallery/index.html`: галерея всех элементов с фильтрами по роли и стилю.
- `assets/ornaments/`: полноразмерные орнаменты (прозрачный PNG, свежие краски), `sloi/` со слоями (только расчистка `_chistyj.webp`, карта красок `_kraski.png`), `borders/` с наборами бордюров (раппорт, начало, конец), `mozaika/`.
- `assets/ornaments/catalog.json`: паспорт каждого элемента: роль, стиль, мотивы, рукопись и лист.
- `SKILL.md`, `scripts/`, `templates/`, `fonts/`: скилл для Claude.

## Скилл для Claude

Claude принимает скилл размером до 30 МБ, а библиотека больше. Поэтому скилл для загрузки лёгкий: в нём описание, скрипты, каталог и превью, а полноразмерные картинки он сам скачивает отсюда (`scripts/fetch_assets.py`).

1. Скачайте [lychnos-byzantine-ornament.zip](https://github.com/lychnos-project/lychnos-byzantine-ornament/raw/main/dist/lychnos-byzantine-ornament.zip) (или соберите сами: `python scripts/make_slim_skill.py`).
2. В Claude: Настройки › Возможности: включите выполнение кода и разрешите загрузку со стандартных сайтов (там есть github.com).
3. Настройки › Возможности › Навыки (Skills) › Загрузить навык: выберите zip.
4. Попросите, например: «Сделай приходской листок к Рождеству в лепестковом стиле».

## Источники

- Biblioteca Apostolica Vaticana, Vat. gr. 1156, Vat. gr. 1162, Vat. gr. 1208 (digi.vatlib.it).
- Bibliothèque nationale de France, Grec 1208 (gallica.bnf.fr / BnF, ark:/12148/btv1b55013447b): шесть ковровых заставок к Словам Иакова Коккиновафского. Средневековые орнаменты находятся в общественном достоянии. Проект учебный и некоммерческий; источник каждого элемента указан в `catalog.json`.
- Мозаика мавзолея Галлы Плацидии, Равенна: фотографии с Wikimedia Commons, авторы и лицензии указаны в `catalog.json` (раздел `sources`).
- Шрифты: Ponomar, GFS Didot, EB Garamond (SIL Open Font License, тексты лицензий в `fonts/`).
