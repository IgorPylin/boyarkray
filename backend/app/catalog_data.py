"""Appendix A assortment. Row 78 is a duplicate of BK-059 and is not a SKU.

Excel prices are not imported. source_name keeps the original spelling.
"""

from __future__ import annotations

CATEGORIES: list[tuple[str, str, int]] = [
    ("vegetables", "Овощи", 1),
    ("greens", "Зелень и салаты", 2),
    ("fruit", "Фрукты и виноград", 3),
    ("exotic", "Экзотические фрукты и цитрусовые", 4),
    ("pickles", "Соленья и маринады", 5),
    ("nuts", "Орехи и семечки", 6),
    ("dried", "Сухофрукты и цукаты", 7),
]

# slug|sku|catalog name|source name or "-" when it matches the catalog name
_RAW = """
vegetables|BK-008|Перец болгарский|-
vegetables|BK-044|Томаты|-
vegetables|BK-045|Томаты розовые(Азербайджан)|-
vegetables|BK-046|Томаты розовые(Узбекистан)|-
vegetables|BK-047|Томаты сливовидные|-
vegetables|BK-048|Томаты черри 250 (упаковка уточняется)|Томаты черри 250
vegetables|BK-049|Томаты черри вес|-
vegetables|BK-050|Томаты черри ветка|-
vegetables|BK-051|Томаты кумато|-
vegetables|BK-052|Томаты желтые|-
vegetables|BK-053|Томаты черри сливовидные|-
vegetables|BK-054|Огурцы длинноплодные|-
vegetables|BK-055|Огурцы среднеплодные|-
vegetables|BK-056|Огурцы кураж|-
vegetables|BK-057|Огурцы корнюшон|-
vegetables|BK-058|Огурцы ТСХ|-
vegetables|BK-064|Корень имбиря|-
vegetables|BK-065|Корень сельдерея|-
vegetables|BK-066|Картофель|-
vegetables|BK-067|Картофель молодой|-
vegetables|BK-068|Картофель беби|-
vegetables|BK-069|Картофель красный|-
vegetables|BK-070|Морковь|-
vegetables|BK-071|Морковь мытая|-
vegetables|BK-072|Морковь молодая|-
vegetables|BK-073|Капуста белокочанная|Капустаб.к
vegetables|BK-074|Капуста молодая|-
vegetables|BK-075|Капуста цветная|-
vegetables|BK-076|Зеленая цветная капуста|-
vegetables|BK-077|Брокколи|-
vegetables|BK-079|Лук репчатый|-
vegetables|BK-080|Лук репчатый красный|Лук ренпчатый красный
vegetables|BK-081|Лук крымский|-
vegetables|BK-082|Лук Шалот|-
vegetables|BK-083|Лук белый|-
vegetables|BK-084|Свекла молодая|-
greens|BK-059|Салат Пекинский|-
greens|BK-060|Салат Айсберг|-
greens|BK-061|Салат радичио|Салат родичьо
greens|BK-062|Руккола|-
greens|BK-063|Руккола микс|-
greens|BK-085|Салат листовой|-
greens|BK-086|Салат листовой в горшочке|-
fruit|BK-030|Яблоки джонаголд|-
fruit|BK-031|Яблоки ред чиф|-
fruit|BK-032|Яблоки малинка|-
fruit|BK-033|Яблоки гала|-
fruit|BK-034|Яблоки голден|-
fruit|BK-035|Яблоки гренни смит|-
fruit|BK-036|Яблоки пинк леди|-
fruit|BK-037|Яблоки медовый хруст|-
fruit|BK-038|Яблоки айдаред|-
fruit|BK-039|Яблоки черный принц|-
fruit|BK-040|Виноград киш-миш|-
fruit|BK-041|Виноград ред глоб|-
fruit|BK-042|Виноград мускат шайн|-
fruit|BK-043|Виноград дамские пальчики|-
exotic|BK-007|Бананы|-
exotic|BK-009|Грейпфрут|-
exotic|BK-010|Апельсины крупные ЮАР|-
exotic|BK-011|Апельсины для сока|-
exotic|BK-012|Мандарины Марокко|-
exotic|BK-013|Мандарины ЮАР|-
exotic|BK-014|Мандарины|-
exotic|BK-015|Помело|Помелло
exotic|BK-016|Манго Таиланд|-
exotic|BK-017|Манго Перу|-
exotic|BK-018|Киви|-
exotic|BK-019|Ананасы|-
exotic|BK-020|Питахайя|-
exotic|BK-021|Маракуйя|-
exotic|BK-022|Личи|-
exotic|BK-023|Инжир|-
exotic|BK-024|Кумкват|-
exotic|BK-025|Мангостин|-
exotic|BK-026|Кокосы|-
exotic|BK-027|Лимоны|-
exotic|BK-028|Лайм|-
pickles|BK-087|Капуста квашеная|-
pickles|BK-088|Морковь по корейски|-
pickles|BK-089|Огурцы соленые ведро 3-6|-
pickles|BK-090|Чеснок маринованный|Чеснок маринованый
pickles|BK-091|Спаржа в маринаде|-
nuts|BK-092|Грецкий орех|-
nuts|BK-093|Кешью жареный|-
nuts|BK-094|Миндаль|-
nuts|BK-095|Кедровый орех|-
nuts|BK-096|Фисташки|-
nuts|BK-097|Лесной орех|-
nuts|BK-102|Семечки подсолнечника|-
nuts|BK-103|Семечки тыквенные|-
nuts|BK-107|Фундук|-
dried|BK-098|Кумкват (раздел сухофруктов; вид уточнить)|Кумкват
dried|BK-099|Манго сушёное|Манго суш
dried|BK-100|Курага|-
dried|BK-101|Изюм|-
dried|BK-104|Киви сушёное|Киви суш
dried|BK-105|Ананас сушёный|Ананас суш
dried|BK-106|Компотная смесь (уточнить)|Комполная смесь
dried|BK-108|Цукаты|-
dried|BK-109|Финики|-
dried|BK-110|Чернослив|-
"""


def _parse(raw: str) -> list[tuple[str, str, str, str, int]]:
    rows: list[tuple[str, str, str, str, int]] = []
    for line in raw.strip().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        slug, sku, name, source = line.split("|")
        source_name = name if source == "-" else source
        source_row = int(sku.split("-")[1])
        rows.append((sku, slug, name, source_name, source_row))
    skus = [row[0] for row in rows]
    if len(rows) != 102 or len(set(skus)) != 102:
        raise RuntimeError(f"Appendix A must contain 102 unique SKUs, got {len(rows)}")
    return rows


# (sku, category slug, name, source_name, source_row)
PRODUCTS: list[tuple[str, str, str, str, int]] = _parse(_RAW)

ALLOWED_UNITS = ("кг", "шт", "упаковка", "ящик", "ведро", "пучок")
