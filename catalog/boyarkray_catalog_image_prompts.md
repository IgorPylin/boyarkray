# Боярский Край Фреш — промпты для генерации изображений

## 1. Единый стиль

Генерировать каждую позицию отдельным изображением, без коллажей. Предлагаемый стиль: реалистичная предметная фотография для современного оптового B2B-каталога. Одинаковый фон, ракурс, свет и масштаб для всей серии; сохранить seed/style reference, если генератор поддерживает. Не добавлять логотип, надписи или неподтверждённую упаковку. Фото иллюстративные, не выдавать за фактический вид поставляемой партии.

## 2. Универсальный промпт (English)

```text
Create one photorealistic commercial product photograph for a premium yet practical B2B fresh produce wholesale catalog. Subject: [PRODUCT], [VISUAL DETAILS]. Show only this exact product, in a small natural arrangement of representative whole specimens, with one cut specimen only if useful for identification. Accurate variety-specific color, shape, size and texture; fresh and believable, with subtle natural imperfections. Clean warm off-white matte background (#F5F5EF), soft diffused daylight from upper left, subtle contact shadow, three-quarter slightly elevated camera angle, neutral white balance, realistic food photography, crisp fine detail, restrained composition. Center the product with 15% breathing room on all sides, consistent scale across the series. No other produce, no text, no labels, no logos, no watermark, no hands, no props, no decorative foliage, no dramatic lighting. Landscape 4:3 crop, single image, suitable for a website product card.
```

Negative prompt (если поддерживается):

```text
illustration, cartoon, CGI, plastic texture, oversaturated colors, extreme macro, multiple product types, collage, text, logo, watermark, price tag, branded packaging, human hands, cluttered background, unrealistic variety, malformed produce
```

Пример: `Subject: Granny Smith apples, three bright green apples with natural lenticels and one neatly cut half.`

Для солений заменить whole specimens на `a small serving in a simple clear glass bowl, visible authentic texture`; для орехов и сухофруктов — `a small loose pile of the exact product on the same matte surface`. Для салата в горшочке оставить нейтральный горшочек; для черри в упаковке не генерировать заявленный вес на этикетке. Не угадывать вид ТСХ, «малинка», компотную смесь и неопределённые упаковки: использовать временную заглушку, пока поставщик не уточнит внешний вид.

## 3. Промпт для обложки сайта

```text
Wide photorealistic editorial photograph for a Moscow B2B fresh produce wholesaler website, an abundant but orderly selection of fresh tomatoes, cucumbers, carrots, potatoes, peppers, leafy salads, apples and citrus in simple unbranded wholesale produce crates, natural daylight, clean modern food supply atmosphere, warm ivory and deep natural green palette, realistic produce textures, no people, no text, no logos, no signage, no meat, no invented warehouse claims. Place produce mostly on the right half, leave clean low-detail negative space on the left for an HTML headline and buttons. Landscape 16:9, high-resolution commercial photography, natural colors.
```

Для мобильного hero отдельный crop 4:5, текст размещать HTML отдельно, не запекать в изображение.

## 4. Промпт для категорий

```text
Photorealistic category thumbnail for a B2B food wholesale website, a compact curated arrangement of [CATEGORY PRODUCTS], clean warm off-white matte background, soft diffused daylight, subtle shadows, elevated three-quarter angle, naturally accurate colors, balanced composition, no text, no logos, no packaging claims, no people, landscape 4:3.
```

| Категория | CATEGORY PRODUCTS | Файл |
|---|---|---|
| Овощи | tomatoes, cucumbers, potatoes, carrots, onions and cabbage | vegetables.webp |
| Зелень и салаты | arugula, iceberg lettuce, radicchio and leaf lettuce | greens.webp |
| Фрукты и виноград | red and green apples and table grapes | fruit.webp |
| Экзотические фрукты и цитрусовые | bananas, mangoes, oranges, limes and dragon fruit | exotic.webp |
| Соленья и маринады | pickled cucumbers, sauerkraut and marinated garlic in plain bowls | pickles.webp |
| Орехи и семечки | walnuts, almonds, cashews, pistachios and pumpkin seeds | nuts.webp |
| Сухофрукты и цукаты | dried apricots, raisins, dates, prunes and candied fruit | dried.webp |

## 5. Карта SKU и имён файлов

Подставлять название в PRODUCT (можно перевести на английский, не меняя сорт). Изображения 1200×900 исходно; экспорт WebP 800×600, желательно до 150 КБ, при необходимости thumbnail 400×300. Сохранять в `assets/images/catalog/`, имя по SKU. Hero — `assets/images/hero-fresh.webp` (1920×1080). Проверить визуально каждую карточку и соответствие сорту.

### Овощи

| PRODUCT | Файл |
|---|---|
| Перец болгарский | bk-008.webp |
| Томаты | bk-044.webp |
| Томаты розовые(Азербайджан) | bk-045.webp |
| Томаты розовые(Узбекистан) | bk-046.webp |
| Томаты сливовидные | bk-047.webp |
| Томаты черри 250 (упаковка уточняется) | bk-048.webp |
| Томаты черри вес | bk-049.webp |
| Томаты черри ветка | bk-050.webp |
| Томаты кумато | bk-051.webp |
| Томаты желтые | bk-052.webp |
| Томаты черри сливовидные | bk-053.webp |
| Огурцы длинноплодные | bk-054.webp |
| Огурцы среднеплодные | bk-055.webp |
| Огурцы кураж | bk-056.webp |
| Огурцы корнюшон | bk-057.webp |
| Огурцы ТСХ | bk-058.webp |
| Корень имбиря | bk-064.webp |
| Корень сельдерея | bk-065.webp |
| Картофель | bk-066.webp |
| Картофель молодой | bk-067.webp |
| Картофель беби | bk-068.webp |
| Картофель красный | bk-069.webp |
| Морковь | bk-070.webp |
| Морковь мытая | bk-071.webp |
| Морковь молодая | bk-072.webp |
| Капуста белокочанная | bk-073.webp |
| Капуста молодая | bk-074.webp |
| Капуста цветная | bk-075.webp |
| Зеленая цветная капуста | bk-076.webp |
| Брокколи | bk-077.webp |
| Лук репчатый | bk-079.webp |
| Лук репчатый красный | bk-080.webp |
| Лук крымский | bk-081.webp |
| Лук Шалот | bk-082.webp |
| Лук белый | bk-083.webp |
| Свекла молодая | bk-084.webp |

### Зелень и салаты

| PRODUCT | Файл |
|---|---|
| Салат Пекинский | bk-059.webp |
| Салат Айсберг | bk-060.webp |
| Салат радичио | bk-061.webp |
| Руккола | bk-062.webp |
| Руккола микс | bk-063.webp |
| Салат листовой | bk-085.webp |
| Салат листовой в горшочке | bk-086.webp |

### Фрукты и виноград

| PRODUCT | Файл |
|---|---|
| Яблоки джонаголд | bk-030.webp |
| Яблоки ред чиф | bk-031.webp |
| Яблоки малинка | bk-032.webp |
| Яблоки гала | bk-033.webp |
| Яблоки голден | bk-034.webp |
| Яблоки гренни смит | bk-035.webp |
| Яблоки пинк леди | bk-036.webp |
| Яблоки медовый хруст | bk-037.webp |
| Яблоки айдаред | bk-038.webp |
| Яблоки черный принц | bk-039.webp |
| Виноград киш-миш | bk-040.webp |
| Виноград ред глоб | bk-041.webp |
| Виноград мускат шайн | bk-042.webp |
| Виноград дамские пальчики | bk-043.webp |

### Экзотические фрукты и цитрусовые

| PRODUCT | Файл |
|---|---|
| Бананы | bk-007.webp |
| Грейпфрут | bk-009.webp |
| Апельсины крупные ЮАР | bk-010.webp |
| Апельсины для сока | bk-011.webp |
| Мандарины Марокко | bk-012.webp |
| Мандарины ЮАР | bk-013.webp |
| Мандарины | bk-014.webp |
| Помело | bk-015.webp |
| Манго Таиланд | bk-016.webp |
| Манго Перу | bk-017.webp |
| Киви | bk-018.webp |
| Ананасы | bk-019.webp |
| Питахайя | bk-020.webp |
| Маракуйя | bk-021.webp |
| Личи | bk-022.webp |
| Инжир | bk-023.webp |
| Кумкват | bk-024.webp |
| Мангостин | bk-025.webp |
| Кокосы | bk-026.webp |
| Лимоны | bk-027.webp |
| Лайм | bk-028.webp |

### Соленья и маринады

| PRODUCT | Файл |
|---|---|
| Капуста квашеная | bk-087.webp |
| Морковь по корейски | bk-088.webp |
| Огурцы соленые ведро 3-6 | bk-089.webp |
| Чеснок маринованный | bk-090.webp |
| Спаржа в маринаде | bk-091.webp |

### Орехи и семечки

| PRODUCT | Файл |
|---|---|
| Грецкий орех | bk-092.webp |
| Кешью жареный | bk-093.webp |
| Миндаль | bk-094.webp |
| Кедровый орех | bk-095.webp |
| Фисташки | bk-096.webp |
| Лесной орех | bk-097.webp |
| Семечки подсолнечника | bk-102.webp |
| Семечки тыквенные | bk-103.webp |
| Фундук | bk-107.webp |

### Сухофрукты и цукаты

| PRODUCT | Файл |
|---|---|
| Кумкват (раздел сухофруктов; вид уточнить) | bk-098.webp |
| Манго сушёное | bk-099.webp |
| Курага | bk-100.webp |
| Изюм | bk-101.webp |
| Киви сушёное | bk-104.webp |
| Ананас сушёный | bk-105.webp |
| Компотная смесь (уточнить) | bk-106.webp |
| Цукаты | bk-108.webp |
| Финики | bk-109.webp |
| Чернослив | bk-110.webp |

