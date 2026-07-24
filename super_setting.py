
import datetime
import json
from pathlib import Path

SETTINGS_PATH = Path(__file__).resolve().with_name(
    "region_delay_universe_neutralization_lib.json"
)

with SETTINGS_PATH.open("r", encoding="utf-8") as f:
    region_delay_universe_neutralization_lib = json.load(f)['MASTER']

region_lib = region_delay_universe_neutralization_lib['regions']
super_delay_lib = region_delay_universe_neutralization_lib['region_delays']
universe_lib = region_delay_universe_neutralization_lib['region_universes']
neutralization_lib = region_delay_universe_neutralization_lib['region_neutralizations']
# neutralization_lib = {
#     "USA": [
#         "NONE",
#     ],
#     "GLB": [
#         "NONE",
#     ],
#     "EUR": [
#         "NONE",
#     ],
#     "ASI": [
#         "NONE",
#     ],
#     "CHN": [
#         "NONE",
#     ],
#     "JPN": [
#         "NONE",
#     ],
#     "AMR": [
#         "NONE",
#     ],
# }

jiraidataset_lib = {
    "USA": {
            1: [
                "analyst4", "analyst16", # 厂
            ],
            0: [

            ],
        },
    "GLB": {
            1: [

            ],
        },
    "EUR": {
            1: [
                "analyst4", "analyst16", # 厂
            ],
            0: [

            ],
        },
    "ASI": {
            1: [

            ],
        },
    "CHN": {
            1: [

            ],
            0: [

            ],
        },
    "IND": {
            1: [

            ],
        },
    "AMR": {
            1: [

            ],
            0: [

            ],
        },
    "JPN": {
            1: [

            ],
            0: [

            ],
        },
}

# 华子现点现杀
khreddataset_lib = {
    "USA": [
        # 1,
        # 0
        ],
    "GLB": [
        1
        ],
    "EUR": [
        1,
        # 0
        ],
    "ASI": [
        # 1
        ],
    "CHN": [
        # 1,
        0
        ],
    "IND": [
        1
        ],
    "AMR": [
        1,
        0
        ],
    "JPN": [
        # 1,
        0
        ],
}

import random
import datetime

# --- 通用辅助生成函数 ---

def _generate_numeric_range(var_name, values, num_variants=3):
    """
    针对数值参数：随机选择上下界和步长，生成分段区间。
    例如: ((turnover>=0.1 && turnover<0.2) || (turnover>=0.3 && turnover<0.4))
    """
    sorted_vals = sorted(list(set(values)))
    n = len(sorted_vals)
    if n < 2:
        return []

    results = []
    for _ in range(num_variants):
        # 1. 随机选择两个索引作为大区间的上下界
        idx_a = random.randint(0, n - 2)
        idx_b = random.randint(idx_a + 1, n - 1)

        # 2. 在这个范围内选择一个 step (索引步长)
        # 如果 step=1, 则是连续区间; step=2, 则如 [0,1), [2,3) 产生间隔
        max_step = max(1, idx_b - idx_a)
        step = random.randint(1, max_step) if max_step > 1 else 1

        conditions = []
        # 从 idx_a 到 idx_b 生成子区间
        for i in range(idx_a, idx_b, step):
            if i + 1 >= n: break
            low = sorted_vals[i]
            high = sorted_vals[i+1]
            conditions.append(f"({var_name} >= {low} && {var_name} < {high})")

        if conditions:
            # 使用 fstring 拼接
            results.append(f"({' || '.join(conditions)})")

    return list(set(results)) # 去重

def _generate_string_range(var_name, values, operator="==", num_variants=3):
    """
    针对字符串/类别参数：Shuffle列表，随机选取子集生成分层。
    支持 '==', '!=', 'in', '!in'
    """
    if not values: return []

    results = []
    for _ in range(num_variants):
        # 1. Shuffle 字符串列表
        shuffled = values[:]
        random.shuffle(shuffled)

        # 2. 根据idx创建分层 (随机截取一段)
        start = random.randint(0, len(shuffled)-1)
        length = random.randint(1, len(shuffled) - start)
        subset = shuffled[start : start + length]

        parts = []
        for v in subset:
            if operator == "in":
                parts.append(f'(in({var_name}, "{v}"))')
            elif operator == "!in":
                parts.append(f'(!in({var_name}, "{v}"))')
            elif operator == "==":
                parts.append(f'({var_name} == "{v}")')
            elif operator == "!=":
                parts.append(f'({var_name} != "{v}")')

        if parts:
            results.append(f"({' || '.join(parts)})")

    return list(set(results))

# --- 具体的条件函数 ---

def classifications_conditions_pos():
    values = ["SIMPLE", "ATOM", "POWER_POOL", "HCAC2025", "ACE2023"]
    return [f'(in(classifications, "{v}"))' for v in values]
def classifications_conditions_neg():
    values = ["SIMPLE", "ATOM", "POWER_POOL", "HCAC2025", "ACE2023"]
    return [f'(!in(classifications, "{v}"))' for v in values]
def classifications_conditions_range():
    values = ["SIMPLE", "ATOM", "POWER_POOL", "HCAC2025", "ACE2023"]
    return _generate_string_range("classifications", values, operator="in")

def category_conditions_pos():
    values = ["NONE", "PRICE_REVERSION", "PRICE_MOMENTUM", "VOLUME", "FUNDAMENTAL",
              "ANALYST", "PRICE_VOLUME", "RELATION", "SENTIMENT"]
    return [f'(category == "{v}")' for v in values]
def category_conditions_neg():
    values = ["NONE", "PRICE_REVERSION", "PRICE_MOMENTUM", "VOLUME", "FUNDAMENTAL",
              "ANALYST", "PRICE_VOLUME", "RELATION", "SENTIMENT"]
    return [f'(category != "{v}")' for v in values]
def category_conditions_range():
    values = ["NONE", "PRICE_REVERSION", "PRICE_MOMENTUM", "VOLUME", "FUNDAMENTAL",
              "ANALYST", "PRICE_VOLUME", "RELATION", "SENTIMENT"]
    return _generate_string_range("category", values, operator="==")

def color_conditions_pos():
    values = ["NONE", "RED", "YELLOW", "GREEN", "BLUE", "PURPLE"]
    return [f'(color == "{v}")' for v in values]
def color_conditions_neg():
    values = ["NONE", "RED", "YELLOW", "GREEN", "BLUE", "PURPLE"]
    return [f'(color != "{v}")' for v in values]
def color_conditions_range():
    values = ["NONE", "RED", "YELLOW", "GREEN", "BLUE", "PURPLE"]
    return _generate_string_range("color", values, operator="==")


datasets = ['analyst11', 'analyst14', 'analyst15', 'analyst16', 'analyst17', 'analyst2', 'analyst20', 'analyst21', 'analyst25', 'analyst27', 'analyst34', 'analyst35', 'analyst4', 'analyst40', 'analyst44', 'analyst6', 'analyst7', 'analyst8', 'analyst9', 'earnings1', 'earnings3', 'earnings4', 'earnings5', 'earnings7', 'fundamental1', 'fundamental11', 'fundamental12', 'fundamental13', 'fundamental14', 'fundamental17', 'fundamental2', 'fundamental21', 'fundamental22', 'fundamental23', 'fundamental25', 'fundamental27', 'fundamental28', 'fundamental3', 'fundamental30', 'fundamental31', 'fundamental44', 'fundamental45', 'fundamental5', 'fundamental6', 'fundamental65', 'fundamental7', 'insiders1', 'institutions1', 'institutions4', 'institutions5', 'institutions6', 'institutions7', 'institutions8', 'macro27', 'macro38', 'model10', 'model106', 'model109', 'model11', 'model110', 'model113', 'model115', 'model116', 'model117', 'model119', 'model12', 'model122', 'model133', 'model135', 'model136', 'model139', 'model14', 'model140', 'model141', 'model15', 'model16', 'model162', 'model163', 'model165', 'model169', 'model17', 'model170', 'model175', 'model176', 'model182', 'model194', 'model2', 'model20', 'model21', 'model210', 'model211', 'model22', 'model23', 'model25', 'model26', 'model27', 'model28', 'model29', 'model30', 'model31', 'model32', 'model33', 'model36', 'model37', 'model38', 'model39', 'model4', 'model40', 'model42', 'model43', 'model44', 'model46', 'model47', 'model5', 'model50', 'model51', 'model52', 'model53', 'model54', 'model55', 'model56', 'model57', 'model58', 'model7', 'model77', 'model8', 'model9', 'news12', 'news17', 'news18', 'news20', 'news21', 'news22', 'news23', 'news29', 'news3', 'news31', 'news42', 'news5', 'news52', 'news54', 'news7', 'news8', 'news87', 'news92', 'option1', 'option11', 'option14', 'option4', 'option6', 'option8', 'option9', 'other1', 'other127', 'other131', 'other137', 'other143', 'other15', 'other160', 'other17', 'other176', 'other193', 'other238', 'other32', 'other326', 'other327', 'other33', 'other349', 'other351', 'other376', 'other378', 'other384', 'other401', 'other407', 'other41', 'other411', 'other416', 'other419', 'other42', 'other423', 'other424', 'other425', 'other427', 'other429', 'other432', 'other434', 'other455', 'other461', 'other47', 'other479', 'other486', 'other492', 'other510', 'other54', 'other62', 'other65', 'other7', 'other72', 'other74', 'other76', 'other78', 'other83', 'other84', 'other85', 'pv1', 'pv103', 'pv113', 'pv13', 'pv24', 'pv25', 'pv27', 'pv28', 'pv29', 'pv3', 'pv30', 'pv7', 'risk64', 'risk69', 'sentiment1', 'shortinterest2', 'shortinterest3', 'shortinterest6', 'shortinterest7', 'socialmedia12', 'socialmedia15', 'socialmedia3', 'socialmedia4', 'socialmedia5', 'socialmedia7', 'socialmedia8']

def dataset_conditions_pos():
    return [f'(in(datasets, "{ds}"))' for ds in datasets]
def dataset_conditions_neg():
    return [f'(!in(datasets, "{ds}"))' for ds in datasets]
def dataset_conditions_range():
    return _generate_string_range("datasets", datasets, operator="in")


def decay_conditions_pos():
    return [f"(decay > {p})" for p in [2**i for i in range(10)]]
def decay_conditions_neg():
    return [f"(decay <= {p})" for p in [2**i for i in range(10)]]
def decay_conditions_range():
    return _generate_numeric_range("decay", [2**i for i in range(10)])

def decay_scores_pos():
    return [f"(decay - {p})" for p in [2**i for i in range(10)]]
def decay_scores_neg():
    return [f"({p} - decay)" for p in [2**i for i in range(10)]]


def favorite_conditions_pos():
    return ["favorite"]
def favorite_conditions_neg():
    return ["!favorite"]


def long_count_conditions_pos():
    return [f"long_count > universe_size(universe) * {p}" for p in [0.3, 0.5]]
def long_count_conditions_neg():
    return [f"(long_count <= universe_size(universe) * {p})" for p in [0.3, 0.5]]
def long_count_conditions_range():
    # 注意：这里值是乘数，我们假设 range 作用于乘数
    # 为了简化，我们直接生成 long_count 的数值范围不太容易，除非我们把 values 定义为 [0.3, 0.5] 并拼接字符串
    # 这里的逻辑稍微复杂，我们用乘数列表生成
    multipliers = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7]
    sorted_vals = sorted(multipliers)
    n = len(sorted_vals)
    results = []
    if n < 2: return []
    for _ in range(3):
        idx_a = random.randint(0, n - 2)
        idx_b = random.randint(idx_a + 1, n - 1)
        step = random.randint(1, max(1, idx_b - idx_a))
        conditions = []
        for i in range(idx_a, idx_b, step):
            if i+1 >= n: break
            low = sorted_vals[i]
            high = sorted_vals[i+1]
            conditions.append(f"(long_count >= universe_size(universe) * {low} && long_count < universe_size(universe) * {high})")
        if conditions:
            results.append(f"({' || '.join(conditions)})")
    return list(set(results))


def long_count_scores_pos():
    return [f"(long_count - universe_size(universe) * {p})" for p in [0.3, 0.5]]
def long_count_scores_neg():
    return [f"(universe_size(universe) * {p} - long_count)" for p in [0.3, 0.5]]


def name_conditions_pos(name):
    return [f"(name == \"{name}\")"]
def name_conditions_neg(name):
    return [f"(name != \"{name}\")"]
# Name is usually unique, range doesn't apply well generically


region = "USA"
def neutralization_conditions_pos(neutralizes = neutralization_lib[region]):
    return [f"(neutralization == \"{v}\")" for v in neutralizes]
def neutralization_conditions_neg(neutralizes = neutralization_lib[region]):
    return [f"(neutralization != \"{v}\")" for v in neutralizes]
def neutralization_conditions_range(neutralizes = neutralization_lib[region]):
    return _generate_string_range("neutralization", neutralizes, operator="==")


def operator_count_conditions_pos():
    return [f"operator_count > {cnt}" for cnt in [1, 5, 9]]
def operator_count_conditions_neg():
    return [f"(operator_count <= {cnt})" for cnt in [1, 5, 9]]
def operator_count_conditions_range():
    return _generate_numeric_range("operator_count", [1, 3, 5, 7, 9, 12, 15])

def operator_count_scores_pos():
    return [f"(operator_count - {cnt})" for cnt in [1, 5, 9]]
def operator_count_scores_neg():
    return [f"({cnt} - operator_count)" for cnt in [1, 5, 9]]


def short_count_conditions_pos():
    return [f"short_count > universe_size(universe) * {p}" for p in [0.3, 0.5]]
def short_count_conditions_neg():
    return [f"(short_count <= universe_size(universe) * {p})" for p in [0.3, 0.5]]
def short_count_conditions_range():
    multipliers = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7]
    sorted_vals = sorted(multipliers)
    n = len(sorted_vals)
    results = []
    if n < 2: return []
    for _ in range(3):
        idx_a = random.randint(0, n - 2)
        idx_b = random.randint(idx_a + 1, n - 1)
        step = random.randint(1, max(1, idx_b - idx_a))
        conditions = []
        for i in range(idx_a, idx_b, step):
            if i+1 >= n: break
            low = sorted_vals[i]
            high = sorted_vals[i+1]
            conditions.append(f"(short_count >= universe_size(universe) * {low} && short_count < universe_size(universe) * {high})")
        if conditions:
            results.append(f"({' || '.join(conditions)})")
    return list(set(results))

def short_count_scores_pos():
    return [f"(short_count - universe_size(universe) * {p})" for p in [0.3, 0.5]]
def short_count_scores_neg():
    return [f"(universe_size(universe) * {p} - short_count)" for p in [0.3, 0.5]]


def tags_conditions_pos():
    tags = ['PowerPoolSelected']
    return [f'in(tags, "{tag}")' for tag in tags]
def tags_conditions_neg():
    tags = ['PowerPoolSelected']
    return [f'!in(tags, "{tag}")' for tag in tags]
def tags_conditions_range():
    tags = ['PowerPoolSelected', 'OtherTag1', 'OtherTag2'] # Assuming more tags might exist
    return _generate_string_range("tags", tags, operator="in")


def truncation_conditions_pos():
    return [f"truncation > {v}" for v in [0.01, 0.1, 1]]
def truncation_conditions_neg():
    return [f"(truncation <= {v})" for v in [0.01, 0.1, 1]]
def truncation_conditions_range():
    return _generate_numeric_range("truncation", [0.01, 0.05, 0.1, 0.5, 1])

def truncation_scores_neg():
    return [f"({v} - truncation)" for v in [0.01, 0.1, 1]]
def truncation_scores_pos():
    return [f"(truncation - {v})" for v in [0.01, 0.1, 1]]


def turnover_conditions_pos():
    return [f"turnover > {v}" for v in [0.05, 0.1, 0.3, 0.7]]
def turnover_conditions_neg():
    return [f"(turnover <= {v})" for v in [0.05, 0.1, 0.3, 0.7]]
def turnover_conditions_range():
    return _generate_numeric_range("turnover", [0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.7])

def turnover_scores_neg():
    return [f"({v} - turnover)" for v in [0.05, 0.1, 0.2, 0.5]]
def turnover_scores_pos():
    return [f"(turnover - {v})" for v in [0.05, 0.1, 0.2, 0.5]]


def universe_conditions_pos():
    return [f'(universe == "{v}")' for v in universe_lib[region]]
def universe_conditions_neg():
    return [f'(universe != "{v}")' for v in universe_lib[region]]
def universe_conditions_range():
    return _generate_string_range("universe", universe_lib[region], operator="==")


def universe_size_conditions_pos(size=1000):
    return [f"universe_size(universe) > {size}"]
def universe_size_conditions_neg(size=1000):
    return [f"(universe_size(universe) <= {size})"]
def universe_size_conditions_range():
    return _generate_numeric_range("universe_size(universe)", [500, 1000, 1500, 2000, 3000])

def universe_size_scores_pos(size=1000):
    return [f"(universe_size(universe) - {size})"]
def universe_size_scores_neg(size=1000):
    return [f"({size} - universe_size(universe))"]


def datafields_conditions_pos(field):
    return [f'(in(datafields, "{field}"))']
def datafields_conditions_neg(field):
    return [f'(!in(datafields, "{field}"))']


def dataset_count_conditions_pos():
    return [f"dataset_count > {v}" for v in [1, 2, 3, 5]]
def dataset_count_conditions_neg():
    return [f"(dataset_count <= {v})" for v in [1, 2, 3, 5]]
def dataset_count_conditions_range():
    return _generate_numeric_range("dataset_count", [1, 2, 3, 4, 5, 6, 8])

def dataset_count_scores_pos():
    return [f"({v} - dataset_count)" for v in [1, 2, 3, 5]]
def dataset_count_scores_neg():
    return [f"(dataset_count - {v})" for v in [1, 2, 3, 5]]


def self_correlation_conditions_pos():
    return [f"self_correlation > {v}" for v in [0.7, 0.5, 0.3, 0.1]]
def self_correlation_conditions_neg():
    return [f"(self_correlation <= {v})" for v in [0.7, 0.5, 0.3, 0.1]]
def self_correlation_conditions_range():
    return _generate_numeric_range("self_correlation", [0.1, 0.3, 0.5, 0.7, 0.9])

def self_correlation_scores_neg():
    return [f"({v} - self_correlation)" for v in [0.7, 0.5, 0.3, 0.1]]
def self_correlation_scores_pos():
    return [f"(self_correlation - {v})" for v in [0.7, 0.5, 0.3, 0.1]]


def prod_correlation_conditions_pos():
    return [f"prod_correlation > {v}" for v in [0.7, 0.5, 0.3, 0.1]]
def prod_correlation_conditions_neg():
    return [f"(prod_correlation <= {v})" for v in [0.7, 0.5, 0.3, 0.1]]
def prod_correlation_conditions_range():
    return _generate_numeric_range("prod_correlation", [0.1, 0.3, 0.5, 0.7, 0.9])

def prod_correlation_scores_neg():
    return [f"({v} - prod_correlation)" for v in [0.7, 0.5, 0.3, 0.1]]
def prod_correlation_scores_pos():
    return [f"(prod_correlation - {v})" for v in [0.7, 0.5, 0.3, 0.1]]


def os_start_date_conditions_pos():
    today = datetime.datetime.today()
    delta_days = [10, 20, 60, 120, 240]
    dates = [(today-datetime.timedelta(day)).strftime('%Y-%m-%d') for day in delta_days]
    return [f"(os_start_date > \"{date}\")" for date in dates]
def os_start_date_conditions_neg():
    today = datetime.datetime.today()
    delta_days = [10, 20, 60, 120, 240]
    dates = [(today-datetime.timedelta(day)).strftime('%Y-%m-%d') for day in delta_days]
    return [f"(os_start_date <= \"{date}\")" for date in dates]
def os_start_date_conditions_range():
    # 对日期进行 Range 生成
    today = datetime.datetime.today()
    delta_days = [10, 30, 60, 90, 120, 180, 240, 360]
    dates = sorted([(today-datetime.timedelta(day)).strftime('%Y-%m-%d') for day in delta_days])
    # 日期字符串可以直接比较大小
    return _generate_numeric_range("os_start_date", dates)


def datacategories_conditions_pos():
    values = "analyst, broker, earnings, fundamental, imbalance, insiders, institutions, \
        macro, model, news, option, other, pv, risk, sentiment, shortinterest, socialmedia".split(',')
    return [f'(in(datacategories, "{v.strip()}"))' for v in values]
def datacategories_conditions_neg():
    values = "analyst, broker, earnings, fundamental, imbalance, insiders, institutions, \
        macro, model, news, option, other, pv, risk, sentiment, shortinterest, socialmedia".split(',')
    return [f'(!in(datacategories, "{v.strip()}"))' for v in values]
def datacategories_conditions_range():
    values = [v.strip() for v in "analyst, broker, earnings, fundamental, imbalance, insiders, institutions, macro, model, news, option, other, pv, risk, sentiment, shortinterest, socialmedia".split(',')]
    return _generate_string_range("datacategories", values, operator="in")


def datacategory_count_conditions_pos():
    return [f"(datacategory_count > {value})" for value in [1, 2, 3, 5]]
def datacategory_count_conditions_neg():
    return [f"(datacategory_count <= {value})" for value in [1, 2, 3, 5]]
def datacategory_count_conditions_range():
    return _generate_numeric_range("datacategory_count", [1, 2, 3, 4, 5, 7])

def datacategory_count_scores_pos():
    return [f"(datacategory_count - {value})" for value in [1, 2, 3, 5]]
def datacategory_count_scores_neg():
    return [f"({value} - datacategory_count)" for value in [1, 2, 3, 5]]


def datafield_count_conditions_neg():
    return [f"(datafield_count <= {v})" for v in [1, 2, 3, 5]]
def datafield_count_conditions_pos():
    return [f"(datafield_count > {v})" for v in [1, 2, 3, 5]]
def datafield_count_conditions_range():
    return _generate_numeric_range("datafield_count", [1, 2, 3, 4, 5, 8])

def datafield_count_scores_neg():
    return [f"({v} - datafield_count)" for v in [1, 2, 3, 5]]
def datafield_count_scores_pos():
    return [f"(datafield_count - {v})" for v in [1, 2, 3, 5]]


def author_yield_rate_conditions_pos():
    return [f"(author_yield_rate > {v})" for v in [100, 500, 1000, 2000]]
def author_yield_rate_conditions_neg():
    return [f"(author_yield_rate <= {v})" for v in [100, 500, 1000, 200]]
def author_yield_rate_conditions_range():
    return _generate_numeric_range("author_yield_rate", [100, 300, 500, 800, 1000, 1500, 2000])

def author_yield_rate_scores_pos():
    return [f"(author_yield_rate - {v})" for v in [100, 500, 1000, 2000]]
def author_yield_rate_scores_neg():
    return [f"({v} - author_yield_rate)" for v in [100, 500, 1000, 2000]]


def author_quarter_yield_rate_conditions_pos():
    return [f"(author_quarter_yield_rate > {v})" for v in [0.5, 1, 1.5]]
def author_quarter_yield_rate_conditions_neg():
    return [f"(author_quarter_yield_rate <= {v})" for v in [0.5, 1, 1.5]]
def author_quarter_yield_rate_conditions_range():
    return _generate_numeric_range("author_quarter_yield_rate", [0.2, 0.5, 0.8, 1, 1.2, 1.5])

def author_quarter_yield_rate_scores_pos():
    return [f"(author_quarter_yield_rate - {v})" for v in [0.5, 1, 1.5]]
def author_quarter_yield_rate_scores_neg():
    return [f"({v} - author_quarter_yield_rate)" for v in [0.5, 1, 1.5]]


def author_tenure_conditions_pos():
    return [f"(author_tenure > {v})" for v in [200, 400, 600, 800]]
def author_tenure_conditions_neg():
    return [f"(author_tenure <= {v})" for v in [200, 400, 600, 800]]
def author_tenure_conditions_range():
    return _generate_numeric_range("author_tenure", [100, 200, 300, 400, 600, 800, 1000])

def author_tenure_scores_pos():
    return [f"(author_tenure - {v})" for v in [200, 400, 600, 800]]
def author_tenure_scores_neg():
    return [f"({v} - author_tenure)" for v in [200, 400, 600, 800]]


def author_activity_conditions_pos():
    return [f"(author_activity > {v})" for v in [0.1, 0.3, 0.5, 0.7, 0.9]]
def author_activity_conditions_neg():
    return [f"(author_activity <= {v})" for v in [0.1, 0.3, 0.5, 0.7, 0.9]]
def author_activity_conditions_range():
    return _generate_numeric_range("author_activity", [0.1, 0.3, 0.5, 0.7, 0.9])

def author_activity_scores_pos():
    return [f"(author_activity - {v})" for v in [0.1, 0.3, 0.5, 0.7, 0.9]]
def author_activity_scores_neg():
    return [f"({v} - author_activity)" for v in [0.1, 0.3, 0.5, 0.7, 0.9]]


def author_distinct_count_regions_conditions_pos():
    return [f"(author_distinct_count_regions > {v})" for v in [1, 3, 5, 10]]
def author_distinct_count_regions_conditions_neg():
    return [f"(author_distinct_count_regions <= {v})" for v in [1, 3, 5, 10]]
def author_distinct_count_regions_conditions_range():
    return _generate_numeric_range("author_distinct_count_regions", [1, 2, 3, 5, 7, 10])

def author_distinct_count_regions_scores_pos():
    return [f"(author_distinct_count_regions - {v})" for v in [1, 3, 5, 10]]
def author_distinct_count_regions_scores_neg():
    return [f"({v} - author_distinct_count_regions)" for v in [1, 3, 5, 10]]


def author_distinct_count_datasetcategory_conditions_pos():
    return [f"(author_distinct_count_datasetcategory > {v})" for v in [5, 10, 15]]
def author_distinct_count_datasetcategory_conditions_neg():
    return [f"(author_distinct_count_datasetcategory <= {v})" for v in [5, 10, 15]]
def author_distinct_count_datasetcategory_conditions_range():
    return _generate_numeric_range("author_distinct_count_datasetcategory", [3, 5, 8, 10, 12, 15])

def author_distinct_count_datasetcategory_scores_pos():
    return [f"(author_distinct_count_datasetcategory - {v})" for v in [5, 10, 15]]
def author_distinct_count_datasetcategory_scores_neg():
    return [f"({v} - author_distinct_count_datasetcategory)" for v in [5, 10, 15]]


def author_distinct_count_dataset_conditions_pos():
    return [f"(author_distinct_count_dataset > {v})" for v in [1, 2, 3, 5]]
def author_distinct_count_dataset_conditions_neg():
    return [f"(author_distinct_count_dataset <= {v})" for v in [1, 2, 3, 5]]
def author_distinct_count_dataset_conditions_range():
    return _generate_numeric_range("author_distinct_count_dataset", [1, 2, 3, 4, 5, 6])

def author_distinct_count_dataset_scores_pos():
    return [f"(author_distinct_count_dataset - {v})" for v in [1, 2, 3, 5]]
def author_distinct_count_dataset_scores_neg():
    return [f"({v} - author_distinct_count_dataset)" for v in [1, 2, 3, 5]]


def author_distinct_count_datafield_conditions_pos():
    return [f"(author_distinct_count_datafield > {v})" for v in [1000, 3000, 5000, 7000]]
def author_distinct_count_datafield_conditions_neg():
    return [f"(author_distinct_count_datafield <= {v})" for v in [1000, 3000, 5000, 7000]]
def author_distinct_count_datafield_conditions_range():
    return _generate_numeric_range("author_distinct_count_datafield", [1000, 2000, 3000, 5000, 7000, 9000])

def author_distinct_count_datafield_scores_pos():
    return [f"(author_distinct_count_datafield - {v})" for v in [1000, 3000, 5000, 7000]]
def author_distinct_count_datafield_scores_neg():
    return [f"({v} - author_distinct_count_datafield)" for v in [1000, 3000, 5000, 7000]]


def author_distinct_count_operator_conditions_pos():
    return [f"(author_distinct_count_operator > {v})" for v in [50, 150, 500, 900]]
def author_distinct_count_operator_conditions_neg():
    return [f"(author_distinct_count_operator <= {v})" for v in [50, 150, 500, 900]]
def author_distinct_count_operator_conditions_range():
    return _generate_numeric_range("author_distinct_count_operator", [50, 100, 150, 300, 500, 700, 900])

def author_distinct_count_operator_scores_pos():
    return [f"(author_distinct_count_operator - {v})" for v in [50, 150, 500, 900]]
def author_distinct_count_operator_scores_neg():
    return [f"({v} - author_distinct_count_operator)" for v in [50, 150, 500, 900]]


def author_distinct_quarter_count_datasetcategory_conditions_pos():
    return [f"(author_distinct_quarter_count_datasetcategory > {v})" for v in [3, 5, 10, 15]]
def author_distinct_quarter_count_datasetcategory_conditions_neg():
    return [f"(author_distinct_quarter_count_datasetcategory <= {v})" for v in [3, 5, 10, 15]]
def author_distinct_quarter_count_datasetcategory_conditions_range():
    return _generate_numeric_range("author_distinct_quarter_count_datasetcategory", [3, 5, 8, 10, 12, 15])

def author_distinct_quarter_count_datasetcategory_scores_pos():
    return [f"(author_distinct_quarter_count_datasetcategory - {v})" for v in [3, 5, 10, 15]]
def author_distinct_quarter_count_datasetcategory_scores_neg():
    return [f"({v} - author_distinct_quarter_count_datasetcategory)" for v in [3, 5, 10, 15]]


def author_distinct_quarter_count_dataset_conditions_pos():
    return [f"(author_distinct_quarter_count_dataset > {v})" for v in [10, 20, 30, 50]]
def author_distinct_quarter_count_dataset_conditions_neg():
    return [f"(author_distinct_quarter_count_dataset <= {v})" for v in [10, 20, 30, 50]]
def author_distinct_quarter_count_dataset_conditions_range():
    return _generate_numeric_range("author_distinct_quarter_count_dataset", [10, 15, 20, 25, 30, 40, 50])

def author_distinct_quarter_count_dataset_scores_pos():
    return [f"(author_distinct_quarter_count_dataset - {v})" for v in [10, 20, 30, 50]]
def author_distinct_quarter_count_dataset_scores_neg():
    return [f"({v} - author_distinct_quarter_count_dataset)" for v in [10, 20, 30, 50]]


def author_distinct_quarter_count_datafield_conditions_pos():
    return [f"(author_distinct_quarter_count_datafield > {v})" for v in [50, 100, 150]]
def author_distinct_quarter_count_datafield_conditions_neg():
    return [f"(author_distinct_quarter_count_datafield <= {v})" for v in [50, 100, 150]]
def author_distinct_quarter_count_datafield_conditions_range():
    return _generate_numeric_range("author_distinct_quarter_count_datafield", [30, 50, 75, 100, 125, 150])

def author_distinct_quarter_count_datafield_scores_pos():
    return [f"(author_distinct_quarter_count_datafield - {v})" for v in [50, 100, 150]]
def author_distinct_quarter_count_datafield_scores_neg():
    return [f"({v} - author_distinct_quarter_count_datafield)" for v in [50, 100, 150]]


def author_distinct_quarter_count_operator_conditions_pos():
    return [f"(author_distinct_quarter_count_operator > {v})" for v in [10, 20, 50]]
def author_distinct_quarter_count_operator_conditions_neg():
    return [f"(author_distinct_quarter_count_operator <= {v})" for v in [10, 20, 50]]
def author_distinct_quarter_count_operator_conditions_range():
    return _generate_numeric_range("author_distinct_quarter_count_operator", [5, 10, 15, 20, 35, 50])

def author_distinct_quarter_count_operator_scores_pos():
    return [f"(author_distinct_quarter_count_operator - {v})" for v in [10, 20, 50]]
def author_distinct_quarter_count_operator_scores_neg():
    return [f"({v} - author_distinct_quarter_count_operator)" for v in [10, 20, 50]]


def author_prod_correlation_conditions_pos():
    return [f"(author_prod_correlation > {v})" for v in [0.01, 0.1, 0.5, 0.7]]
def author_prod_correlation_conditions_neg():
    return [f"(author_prod_correlation <= {v})" for v in [0.01, 0.1, 0.5, 0.7]]
def author_prod_correlation_conditions_range():
    return _generate_numeric_range("author_prod_correlation", [0.01, 0.05, 0.1, 0.3, 0.5, 0.7])

def author_prod_correlation_scores_pos():
    return [f"(author_prod_correlation - {v})" for v in [0.01, 0.1, 0.5, 0.7]]
def author_prod_correlation_scores_neg():
    return [f"({v} - author_prod_correlation)" for v in [0.01, 0.1, 0.5, 0.7]]


def author_self_correlation_conditions_pos():
    return [f"(author_self_correlation > {v})" for v in [0.01, 0.1, 0.5, 0.7]]
def author_self_correlation_conditions_neg():
    return [f"(author_self_correlation <= {v})" for v in [0.01, 0.1, 0.5, 0.7]]
def author_self_correlation_conditions_range():
    return _generate_numeric_range("author_self_correlation", [0.01, 0.05, 0.1, 0.3, 0.5, 0.7])

def author_self_correlation_scores_pos():
    return [f"(author_self_correlation - {v})" for v in [0.01, 0.1, 0.5, 0.7]]
def author_self_correlation_scores_neg():
    return [f"({v} - author_self_correlation)" for v in [0.01, 0.1, 0.5, 0.7]]


def author_sharpe_conditions_pos():
    return [f"(author_sharpe > {v})" for v in [1, 1.58, 2, 4]]
def author_sharpe_conditions_neg():
    return [f"(author_sharpe <= {v})" for v in [1, 1.58, 2, 4]]
def author_sharpe_conditions_range():
    return _generate_numeric_range("author_sharpe", [0.5, 1, 1.58, 2, 3, 4, 5])

def author_sharpe_scores_pos():
    return [f"(author_sharpe - {v})" for v in [1, 1.58, 2, 4]]
def author_sharpe_scores_neg():
    return [f"({v} - author_sharpe)" for v in [1, 1.58, 2, 4]]


def author_turnover_conditions_pos():
    return [f"(author_turnover > {v})" for v in [0.01, 0.05, 0.1, 0.5]]
def author_turnover_conditions_neg():
    return [f"(author_turnover <= {v})" for v in [0.01, 0.05, 0.1, 0.5]]
def author_turnover_conditions_range():
    return _generate_numeric_range("author_turnover", [0.01, 0.03, 0.05, 0.1, 0.2, 0.5])

def author_turnover_scores_pos():
    return [f"(author_turnover - {v})" for v in [0.01, 0.05, 0.1, 0.5]]
def author_turnover_scores_neg():
    return [f"({v} - author_turnover)" for v in [0.01, 0.05, 0.1, 0.5]]


def author_fitness_conditions_pos():
    return [f"(author_fitness > {v})" for v in [1, 2, 4]]
def author_fitness_conditions_neg():
    return [f"(author_fitness <= {v})" for v in [1, 2, 4]]
def author_fitness_conditions_range():
    return _generate_numeric_range("author_fitness", [0.5, 1, 1.5, 2, 3, 4, 5])

def author_fitness_scores_pos():
    return [f"(author_fitness - {v})" for v in [1, 2, 4]]
def author_fitness_scores_neg():
    return [f"({v} - author_fitness)" for v in [1, 2, 4]]


def author_returns_to_drawdown_conditions_pos():
    return [f"(author_returns_to_drawdown > {v})" for v in [1, 2, 3, 4]]
def author_returns_to_drawdown_conditions_neg():
    return [f"(author_returns_to_drawdown <= {v})" for v in [1, 2, 3, 4]]
def author_returns_to_drawdown_conditions_range():
    return _generate_numeric_range("author_returns_to_drawdown", [0.5, 1, 1.5, 2, 2.5, 3, 4])

def author_returns_to_drawdown_scores_pos():
    return [f"(author_returns_to_drawdown - {v})" for v in [1, 2, 3, 4]]
def author_returns_to_drawdown_scores_neg():
    return [f"({v} - author_returns_to_drawdown)" for v in [1, 2, 3, 4]]


def one_score_pos(): return [f"(1)"]
def one_score_neg(): return [f"(-1)"]

def one_conditions_pos(): return [f"(1)"]
def one_conditions_neg(): return [f"(0)"]

def zero_score_pos(): return [f"(0.1**100)"]
def zero_score_neg(): return [f"(-0.1**100)"]

condition_functions = [

    [classifications_conditions_pos,
    classifications_conditions_neg,
    # classifications_conditions_range
    ],

    [one_conditions_pos,
    one_conditions_neg],

    # [name_conditions_pos,
    # name_conditions_neg],

    [neutralization_conditions_pos,
    neutralization_conditions_neg,
    # neutralization_conditions_range
    ],

    [universe_conditions_pos,
    universe_conditions_neg,
    # universe_conditions_range
    ],

    [tags_conditions_pos,
    tags_conditions_neg,
    # tags_conditions_range
    ],

    [truncation_conditions_pos,
    truncation_conditions_neg,
    # truncation_conditions_range
    ],

    [turnover_conditions_pos,
    turnover_conditions_neg,
    # turnover_conditions_range
    ],

    [universe_size_conditions_pos,
    universe_size_conditions_neg,
    # universe_size_conditions_range
    ],

    # [datafields_conditions_pos,
    # datafields_conditions_neg],

    [dataset_conditions_pos,
    dataset_conditions_neg,
    # dataset_conditions_range
    ],

    [dataset_count_conditions_pos,
    dataset_count_conditions_neg,
    # dataset_count_conditions_range
    ],

    [operator_count_conditions_pos,
    operator_count_conditions_neg,
    # operator_count_conditions_range
    ],

    [datacategories_conditions_pos,
    datacategories_conditions_neg,
    # datacategories_conditions_range
    ],

    [datacategory_count_conditions_pos,
    datacategory_count_conditions_neg,
    # datacategory_count_conditions_range
    ],

    [datafield_count_conditions_pos,
    datafield_count_conditions_neg,
    # datafield_count_conditions_range
    ],

    [long_count_conditions_pos,
    long_count_conditions_neg,
    # long_count_conditions_range
    ],

    [short_count_conditions_pos,
    short_count_conditions_neg,
    # short_count_conditions_range
    ],

    [prod_correlation_conditions_pos,
    prod_correlation_conditions_neg,
    # prod_correlation_conditions_range
    ],

    [self_correlation_conditions_pos,
    self_correlation_conditions_neg,
    # self_correlation_conditions_range
    ],

    # truncation repeated in original list, keeping order
    [truncation_conditions_pos,
    truncation_conditions_neg,
    # truncation_conditions_range
    ],

    # turnover repeated
    [turnover_conditions_pos,
    turnover_conditions_neg,
    # turnover_conditions_range
    ],

    # universe_size repeated
    [universe_size_conditions_pos,
    universe_size_conditions_neg,
    # universe_size_conditions_range
    ],

    [favorite_conditions_pos,
    favorite_conditions_neg],

    [os_start_date_conditions_pos,
    os_start_date_conditions_neg,
    # os_start_date_conditions_range
    ],

    [color_conditions_pos,
    color_conditions_neg,
    # color_conditions_range
    ],

    [author_yield_rate_conditions_pos,
    author_yield_rate_conditions_neg,
    # author_yield_rate_conditions_range
    ],

    [author_quarter_yield_rate_conditions_pos,
    author_quarter_yield_rate_conditions_neg,
    # author_quarter_yield_rate_conditions_range
    ],

    [author_tenure_conditions_pos,
    author_tenure_conditions_neg,
    # author_tenure_conditions_range
    ],

    [author_activity_conditions_pos,
    author_activity_conditions_neg,
    # author_activity_conditions_range
    ],

    [author_distinct_count_regions_conditions_pos,
    author_distinct_count_regions_conditions_neg,
    # author_distinct_count_regions_conditions_range
    ],

    [author_distinct_count_datasetcategory_conditions_pos,
    author_distinct_count_datasetcategory_conditions_neg,
    # author_distinct_count_datasetcategory_conditions_range
    ],

    [author_distinct_count_dataset_conditions_pos,
    author_distinct_count_dataset_conditions_neg,
    # author_distinct_count_dataset_conditions_range
    ],

    [author_distinct_count_datafield_conditions_pos,
    author_distinct_count_datafield_conditions_neg,
    # author_distinct_count_datafield_conditions_range
    ],

    [author_distinct_count_operator_conditions_pos,
    author_distinct_count_operator_conditions_neg,
    # author_distinct_count_operator_conditions_range
    ],

    [author_distinct_quarter_count_datasetcategory_conditions_pos,
    author_distinct_quarter_count_datasetcategory_conditions_neg,
    # author_distinct_quarter_count_datasetcategory_conditions_range
    ],

    [author_distinct_quarter_count_dataset_conditions_pos,
    author_distinct_quarter_count_dataset_conditions_neg,
    # author_distinct_quarter_count_dataset_conditions_range
    ],

    [author_distinct_quarter_count_datafield_conditions_pos,
    author_distinct_quarter_count_datafield_conditions_neg,
    # author_distinct_quarter_count_datafield_conditions_range
    ],

    [author_distinct_quarter_count_operator_conditions_pos,
    author_distinct_quarter_count_operator_conditions_neg,
    # author_distinct_quarter_count_operator_conditions_range
    ],

    [author_prod_correlation_conditions_pos,
    author_prod_correlation_conditions_neg,
    # author_prod_correlation_conditions_range
    ],

    [author_self_correlation_conditions_pos,
    author_self_correlation_conditions_neg,
    # author_self_correlation_conditions_range
    ],

    [author_sharpe_conditions_pos,
    author_sharpe_conditions_neg,
    # author_sharpe_conditions_range
    ],

    [author_turnover_conditions_pos,
    author_turnover_conditions_neg,
    # author_turnover_conditions_range
    ],

    [author_fitness_conditions_pos,
    author_fitness_conditions_neg,
    # author_fitness_conditions_range
    ],

    [author_returns_to_drawdown_conditions_pos,
    author_returns_to_drawdown_conditions_neg,
    # author_returns_to_drawdown_conditions_range
    ],
]

score_functions = [
    [one_score_pos,
    one_score_neg],

    [zero_score_pos,
    zero_score_neg],

    [truncation_scores_pos,
    truncation_scores_neg],

    [turnover_scores_pos,
    turnover_scores_neg],

    [universe_size_scores_pos,
    universe_size_scores_neg],

    [dataset_count_scores_pos,
    dataset_count_scores_neg],

    [operator_count_scores_pos,
    operator_count_scores_neg],

    [datacategory_count_scores_pos,
    datacategory_count_scores_neg],

    [datafield_count_scores_pos,
    datafield_count_scores_neg],

    [long_count_scores_pos,
    long_count_scores_neg],

    [short_count_scores_pos,
    short_count_scores_neg],

    [prod_correlation_scores_pos,
    prod_correlation_scores_neg],

    [self_correlation_scores_pos,
    self_correlation_scores_neg],

    [truncation_scores_pos,
    truncation_scores_neg],

    [turnover_scores_pos,
    turnover_scores_neg],

    [author_yield_rate_scores_pos,
    author_yield_rate_scores_neg],

    [author_quarter_yield_rate_scores_pos,
    author_quarter_yield_rate_scores_neg],

    [author_tenure_scores_pos,
    author_tenure_scores_neg],

    [author_activity_scores_pos,
    author_activity_scores_neg],

    [author_distinct_count_regions_scores_pos,
    author_distinct_count_regions_scores_neg],

    [author_distinct_count_datasetcategory_scores_pos,
    author_distinct_count_datasetcategory_scores_neg],

    [author_distinct_count_dataset_scores_pos,
    author_distinct_count_dataset_scores_neg],

    [author_distinct_count_datafield_scores_pos,
    author_distinct_count_datafield_scores_neg],

    [author_distinct_count_operator_scores_pos,
    author_distinct_count_operator_scores_neg],

    [author_distinct_quarter_count_datasetcategory_scores_pos,
    author_distinct_quarter_count_datasetcategory_scores_neg],

    [author_distinct_quarter_count_dataset_scores_pos,
    author_distinct_quarter_count_dataset_scores_neg],

    [author_distinct_quarter_count_datafield_scores_pos,
    author_distinct_quarter_count_datafield_scores_neg],

    [author_distinct_quarter_count_operator_scores_pos,
    author_distinct_quarter_count_operator_scores_neg],

    [author_prod_correlation_scores_pos,
    author_prod_correlation_scores_neg],

    [author_self_correlation_scores_pos,
    author_self_correlation_scores_neg],

    [author_sharpe_scores_pos,
    author_sharpe_scores_neg],

    [author_turnover_scores_pos,
    author_turnover_scores_neg],

    [author_fitness_scores_pos,
    author_fitness_scores_neg],

    [author_returns_to_drawdown_scores_pos,
    author_returns_to_drawdown_scores_neg],

]



selections = {
    "POSITIVE": [],
    "NON_ZERO": [],
    "NON_NAN": []
}

combos = [
    # # 等权
    # "alpha_new = alpha; (1)",

    # combo_a
    "# Combo_a \nalpha_new = alpha; (combo_a(alpha_new))",
    "Combo_a with 250 \nalpha_new = alpha; alpha_new = alpha; combo_a(alpha_new, nlength = 250, mode = 'algo1')",
    "Combo_a with 500 \nalpha_new = alpha; combo_a(alpha_new, nlength = 500, mode = 'algo1')",
    # 三周期组合
    "# Combo_a with three-period combination \nalpha_new = alpha; w1 = combo_a(alpha_new, nlength = 40, mode = 'algo1'); w2 = combo_a(alpha_new, nlength = 160, mode = 'algo1'); w3 = combo_a(alpha_new, nlength = 252, mode = 'algo1'); (scale(w1) + scale(w2) + scale(w3))",
    # 三周期组合: 平方
    "# Combo_a with three-period combination: square \nalpha_new = alpha; w1 = combo_a(alpha_new, nlength = 40, mode = 'algo1'); w2 = combo_a(alpha_new, nlength = 160, mode = 'algo1'); w3 = combo_a(alpha_new, nlength = 252, mode = 'algo1'); (signed_power(scale(w2) + scale(w3) + scale(w1),2))"

    # 波动率加速
    "# Acceleration of volatility \nalpha_new = alpha; stats = generate_stats(alpha_new); std = ts_std_dev(stats.returns, 60); std_crowd = std /ts_delay(std,60); (ts_rank(-std_crowd ,500))",
    # 波动率调节组合
    "# Volatility regulation combination \nalpha_new = alpha; stats = generate_stats(alpha_new); chang = ts_std_dev(stats.pnl, 252); (scale((combo_a(alpha_new, nlength = 500, mode = 'algo1'))*if_else(rank(chang)>0.5,1,0.1)))",
    # 波动率调节三周期组合
    "# Volatility regulation three-cycle combination \nalpha_new = alpha; stats = generate_stats(alpha_new); chang = ts_std_dev(stats.pnl, 252); w1 = combo_a(alpha_new, nlength = 40, mode ='algo1'); w2 = combo_a(alpha_new, nlength = 160, mode = 'algo1'); w3 = combo_a(alpha_new, nlength = 252, mode = 'algo1'); scale((signed_power(scale(w1) + scale(w2) + scale(w3),2))*rank(chang))",

    # 动量择时加权
    "# Momentum is weighted at the right time \nalpha_new = alpha; stats = generate_stats(alpha_new); mom60 = ts_sum(stats.returns, 60); market_on = ts_rank(ts_mean(mom60, 120), 250) > 0.6; w = if_else(market_on, ts_rank(mom60, 500), 1); (w)",
    # 最大相关性剔除
    "# Maximum correlation culling \nalpha_new = alpha; stats = generate_stats(alpha_new); innerCorr = self_corr(stats.returns, 500); ic = if_else(innerCorr == 1.0, nan, innerCorr); maxCorr = reduce_max(ic); (1 - maxCorr)",
    # 相关性与动量比值融合
    "# Correlation and momentum ratio are fused \nalpha_new = alpha; stats = generate_stats(alpha_new); w1 = (1+ts_mean(stats.returns, 20))/(1+ts_mean(stats.returns,252)); w2 = (ts_mean(stats.returns, 63)/ts_std_dev(stats.returns, 63))/reduce_powersum(self_corr(stats.returns, 252),constant = 2); (scale(w1)+scale(w2))",
    # 相关性与三周期融合
    "# Correlation and three-cycle fusion \nalpha_new = alpha; stats = generate_stats(alpha_new); w1 = combo_a(alpha_new, nlength = 40, mode = 'algo1'); w2 = combo_a(alpha_new, nlength = 160, mode = 'algo1'); w3 = combo_a(alpha_new, nlength = 252, mode = 'algo1'); w4 = (ts_mean(stats.returns, 126) / ts_std_dev(stats.returns, 126))/reduce_powersum(self_corr(stats.returns, 252), constant = 2); (scale(w4) + scale(w2) + scale(w3) + scale(w1))",

    # ygo: 简易均值-方差优化
    "# Simple mean-variance optimization \nalpha_new = alpha; stats = generate_stats(alpha_new); expected_returns = reduce_avg(self_corr(stats.returns,252), threshold=0); demeaned_returns = stats.returns - expected_returns; covariance_matrix = reduce_sum(self_corr(demeaned_returns* demeaned_returns ,252)); portfolio_return = reduce_sum(self_corr(expected_returns,252)); portfolio_variance = reduce_sum((self_corr(covariance_matrix ,252))); (portfolio_return/sqrt(portfolio_variance))",
    # ygo: sharpe比率加权: USA，EUR比等权表现较好，ASI打平，GLB跑输
    "# Sharpe ratio weighted \nalpha_new = alpha; stats = generate_stats(alpha_new); portfolio_return = ts_sum(stats.returns,252); portfolio_stddev = ts_std_dev(stats.returns,252); (portfolio_return/portfolio_stddev)",
    # ygo: 波动抑制
    "# Fluctuation suppression \nalpha_new = alpha; stats = generate_stats(alpha_new); (1/ts_std_dev(stats.returns,252))",

    # self: 基于"特异性收益"的夏普比率进行加权
    "# Weighted based on the Sharpe ratio of specific return \nalpha_new = alpha; stats = generate_stats(alpha_new); parent_factor_returns = ts_mean(stats.returns, 252); idiosyncratic_returns = ts_regression(stats.returns, parent_factor_returns, 252, rettype=0); ts_ir(idiosyncratic_returns, 252)",
    # self: 下行风险调整后收益加权 (Sortino-like Ratio)
    "# Downside risk-adjusted return weighting (Sortino-like ratio) \nalpha_new = alpha; stats = generate_stats(alpha_new); negative_returns = if_else(stats.returns < 0, stats.returns, 0); negative_days = if_else(stats.returns < 0, 1, 0); downside_deviation = sqrt(ts_sum(power(negative_returns, 2), 252) / (ts_sum(negative_days, 252) + 1)); ts_mean(stats.returns, 252) / (downside_deviation + 0.0000000001)",
    # self: 分散化条件门控的表现加权
    "# Performance weighting of decentralized conditional gating \nalpha_new = alpha; stats = generate_stats(alpha_new); correlation_matrix = self_corr(stats.pnl, 500); diversification_score = 1 - (reduce_norm(correlation_matrix) - 1); condition = (ts_arg_max(diversification_score, 20) == 0); performance_weight = combo_a(alpha_new, nlength=252, mode='algo1'); \ngated_weight = if_else(condition, performance_weight, 0); signed_power(gated_weight, 2)",
    # self: InfoNCE-like weighting 目标：最大化与正收益因子的相似度，最小化与负收益因子的相似度
    '# InfoNCE-like weighting: Maximize the similarity with positive yield factors and minimize the similarity with negative yield factors \nalpha_new = alpha; \nstats = generate_stats(alpha_new); \nrecent_returns = ts_mean(stats.returns, 20); \ncorr_matrix_positives_ = self_corr(if_else(recent_returns > 0, stats.returns, nan), 252); \ncorr_matrix_negatives_ = self_corr(if_else(recent_returns < 0, stats.returns, nan), 252); \nsim_to_positives = reduce_avg(if_else(corr_matrix_negatives_ == 1.0, nan, corr_matrix_negatives_)); \nsim_to_negatives = reduce_avg(if_else(corr_matrix_positives_ == 1.0, nan, corr_matrix_positives_)); \ninfo_nce_score = sim_to_positives / (sim_to_positives + sim_to_negatives); \n(scale(info_nce_score))',
    # self: 杠铃策略
    '# Factor Barbell Strategy (80% Safety, 20% Risk) \nsafety_weight_ratio = 0.8; \nalpha_new = alpha; \nstats = generate_stats(alpha_new); \nsafety_weight = 1 / ts_std_dev(stats.returns, 252); \nrisk_weight = ts_sum(stats.returns, 60); \nfinal_weight = safety_weight_ratio * power(rank(safety_weight), 2) + (1 - safety_weight_ratio) * power(rank(risk_weight), 2); \nscale(final_weight)',
    '# Factor Barbell Strategy (60% Safety, 40% Risk) \nsafety_weight_ratio = 0.6; \nalpha_new = alpha; \nstats = generate_stats(alpha_new); \nsafety_weight = 1 / ts_std_dev(stats.returns, 252); \nrisk_weight = ts_sum(stats.returns, 60); \nfinal_weight = safety_weight_ratio * power(rank(safety_weight), 2) + (1 - safety_weight_ratio) * power(rank(risk_weight), 2); \nscale(final_weight)',

    # AI
    '# ts_decay_linear of 1/ts_std_dev \nalpha_new = alpha; \nstats = generate_stats(alpha_new); \nts_decay_linear(1/ts_std_dev(stats.returns,252), 128)',
    '# ts_decay_linear of ts_entropy/self_corr \nalpha_new = alpha; \nstats = generate_stats(alpha_new); \nts_decay_linear(ts_entropy(stats.returns,66)/reduce_sum(self_corr(stats.returns,66)), 66)',
]

combo_group = {
    'USA': {
        1: {
            # 'analyst': [
            #     'anl52_3000_backfill_d1_02c',
            #     'anl52_3000_backfill_d1_05c',
            #     'anl52_3000_backfill_d1_5c',
            # ],
            'earnings': [
                'bucket(rank(ern3_next_interval), range="0.1, 1, 0.1")',
                'bucket(rank(ern3_next_reptime), range="0.1, 1, 0.1")',
                'bucket(rank(ern3_pre_interval), range="0.1, 1, 0.1")',
            ],
            # 'fundamental': [
            #     'bucket(rank(operating_income), range="0.1, 1, 0.1")',
            #     'bucket(rank(sales), range="0.1, 1, 0.1")',
            #     'bucket(rank(liabilities), range="0.1, 1, 0.1")',
            # ],
            # 没有ILLIQUID_MINVOL1M
            'imbalance': [
                'bucket(rank(imb1_imbalance), range="0.1, 1, 0.1")',
                'bucket(rank(imb1_datatime), range="0.1, 1, 0.1")',
                'bucket(rank(imb1_value), range="0.1, 1, 0.1")',
            ],
            'insiders': [
                'bucket(rank(vec_avg(insd1_holdings)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(insd1_gvkey)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(insd1_tradesignificance)), range="0.1, 1, 0.1")',
            ],
            'institutions': [
                'bucket(rank(io_fund_holding), range="0.1, 1, 0.1")',
                'bucket(rank(io_fund_pct), range="0.1, 1, 0.1")',
                'bucket(rank(io_fund_number), range="0.1, 1, 0.1")',
            ],
            'macro': [
                'bucket(rank(mcr38_last), range="0.1, 1, 0.1")',
                'bucket(rank(mcr38_bb_direction), range="0.1, 1, 0.1")',
                'bucket(rank(mcr38_change), range="0.1, 1, 0.1")',
            ],
            # 'model': [
            #     'mdl10_group_name',
            #     'bucket(rank(star_arm_score_5), range="0.1, 1, 0.1")',
            #     'bucket(rank(star_arm_secondary_earnings_score), range="0.1, 1, 0.1")',
            # ],
            'news': [
                'bucket(rank(nws12_afterhsz_sl), range="0.1, 1, 0.1")',
                'bucket(rank(news_cap), range="0.1, 1, 0.1")',
                'bucket(rank(news_atr14), range="0.1, 1, 0.1")',
            ],
            'option': [
                'bucket(rank(pcr_oi_270), range="0.1, 1, 0.1")',
                'bucket(rank(implied_volatility_call_270), range="0.1, 1, 0.1")',
                'bucket(rank(implied_volatility_put_270), range="0.1, 1, 0.1")',
            ],
            # 'other': [
            #     'oth455_competitor_n2v_p10_q50_w1_kmeans_cluster_10',
            #     'oth455_customer_n2v_p10_q50_w5_kmeans_cluster_10',
            #     'oth455_relation_n2v_p50_q200_w5_kmeans_cluster_20',
            # ],
            # 'pv': [
            #     'pv13_r2_min2_3000_sector',
            #     'pv13_h_min2_3000_sector',
            #     'pv13_r2_min20_3000_sector',
            # ],
            'risk': [
                'bucket(rank(rsk70_mfm2_usfast_1drevrsl), range="0.1, 1, 0.1")',
                'bucket(rank(rsk62_1_return), range="0.1, 1, 0.1")',
                'bucket(rank(rsk62_5_return), range="0.1, 1, 0.1")',
            ],
            'sentiment': [
                'bucket(rank(vec_avg(snt27_avgranking_19)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(snt27_relpopularity08_11)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(snt27_new_atlas_domain_1)), range="0.1, 1, 0.1")',
            ],
            # 'shortinterest': [
            #     'bucket(rank(star_si_insown_pct), range="0.1, 1, 0.1")',
            #     'star_si_sector_rank',
            #     'star_si_cap_rank',
            # ],
            'socialmedia': [
                'bucket(rank(scl12_buzz), range="0.1, 1, 0.1")',
                'bucket(rank(snt_buzz), range="0.1, 1, 0.1")',
                'bucket(rank(snt_social_volume), range="0.1, 1, 0.1")',
            ],
        },
    },
    'GLB': {
        1: {
            # 'analyst': [
            #     'anl52_3000_backfill_d1_02c',
            #     'anl52_3000_backfill_d1_05c',
            #     'anl52_2000_backfill_d1_05c',
            # ],
            'earnings': [
                'bucket(rank(ern3_next_interval), range="0.1, 1, 0.1")',
                'bucket(rank(ern3_next_reptime), range="0.1, 1, 0.1")',
                'bucket(rank(ern3_pre_reptime), range="0.1, 1, 0.1")',
            ],
            # 'fundamental': [],
            'imbalance': [
                'bucket(rank(imb1_imbalance), range="0.1, 1, 0.1")',
                'bucket(rank(imb1_datatime), range="0.1, 1, 0.1")',
                'bucket(rank(imb1_value), range="0.1, 1, 0.1")',
            ],
            'insiders': [
                'bucket(rank(vec_avg(insd1_gvkey)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(insd1_tradesignificance)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(insd1_shares)), range="0.1, 1, 0.1")',
            ],
            'institutions': [
                'bucket(rank(io_fund_pct), range="0.1, 1, 0.1")',
                'bucket(rank(io_fund_number), range="0.1, 1, 0.1")',
                'bucket(rank(io_fund_mv), range="0.1, 1, 0.1")',
            ],
            'macro': [
                'bucket(rank(mcr38_bb_direction), range="0.1, 1, 0.1")',
                'bucket(rank(mcr38_change), range="0.1, 1, 0.1")',
                'bucket(rank(mcr38_volume), range="0.1, 1, 0.1")',
            ],
            # 'model': [],
            'news': [
                'bucket(rank(news_cap), range="0.1, 1, 0.1")',
                'bucket(rank(news_atr14), range="0.1, 1, 0.1")',
                'bucket(rank(news_eod_close), range="0.1, 1, 0.1")',
            ],
            'option': [
                'bucket(rank(pcr_oi_270), range="0.1, 1, 0.1")',
                'bucket(rank(implied_volatility_put_270), range="0.1, 1, 0.1")',
                'bucket(rank(implied_volatility_call_270), range="0.1, 1, 0.1")',
            ],
            # 'other': [
            #     'oth455_customer_n2v_p10_q50_w5_kmeans_cluster_10',
            #     'oth455_relation_n2v_p50_q200_w5_kmeans_cluster_20',
            #     'oth455_competitor_n2v_p50_q200_w4_kmeans_cluster_20',
            # ],
            # 'pv': [],
            'risk': [
                'bucket(rank(rsk62_5_return), range="0.1, 1, 0.1")',
                'bucket(rank(rsk62_1_return), range="0.1, 1, 0.1")',
                'bucket(rank(rsk70_mfm2_usfast_1drevrsl), range="0.1, 1, 0.1")',
            ],
            'sentiment': [
                'bucket(rank(snt1_d1_analystcoverage), range="0.1, 1, 0.1")',
                'bucket(rank(snt1_d1_netrecpercent), range="0.1, 1, 0.1")',
                'bucket(rank(snt1_cored1_score), range="0.1, 1, 0.1")',
            ],
            # 'shortinterest': [
            #     'bucket(rank(shrt2_t3m_volatility_rank), range="0.1, 1, 0.1")',
            #     'bucket(rank(shrt3_bar), range="0.1, 1, 0.1")',
            #     'star_si_cap_rank',
            # ],
            'socialmedia': [
                'bucket(rank(snt_buzz), range="0.1, 1, 0.1")',
                'bucket(rank(snt_social_value), range="0.1, 1, 0.1")',
                'bucket(rank(snt_social_volume), range="0.1, 1, 0.1")',
            ],
        },
    },
    'EUR': {
        1: {
            'analyst': [
                'bucket(rank(anl11_citreg_industryperc), range="0.1, 1, 0.1")',
                'bucket(rank(anl11_cit1reg_industryrnk), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(anl4_ady_down)), range="0.1, 1, 0.1")',
            ],
            'earnings': [
                'bucket(rank(vec_avg(nws77_document_sentiment)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(ern11_composite_sentiment_score)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(nws77_composite_sentiment_score)), range="0.1, 1, 0.1")',
            ],
            'fundamental': [
                'bucket(rank(enterprise_value), range="0.1, 1, 0.1")',
                'bucket(rank(cashflow_fin), range="0.1, 1, 0.1")',
                'bucket(rank(cashflow_op), range="0.1, 1, 0.1")',
            ],
            'insiders': [
                'bucket(rank(vec_avg(insd1_gvkey)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(insd1_price)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(insd1_shares)), range="0.1, 1, 0.1")',
            ],
            # 没有ILLIQUID_MINVOL1M
            'institutions': [
                'bucket(rank(vec_avg(inst1_value)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(inst1_shares)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(inst1_holdings)), range="0.1, 1, 0.1")',
            ],
            # 没有ILLIQUID_MINVOL1M, 没有D0
            'macro': [
                'bucket(rank(mcr10_value), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(mcr27_company_jobsactive)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(mcr27_country)), range="0.1, 1, 0.1")',
            ],
            'model': [
                'bucket(rank(oth432_aitl_trkdpitdeltapredict_funda_predict), range="0.1, 1, 0.1")',
                'bucket(rank(oth432_deltapredictfcf_q_predict), range="0.1, 1, 0.1")',
                'bucket(rank(mdl50_bk_drai_score_chg_1w), range="0.1, 1, 0.1")',
            ],
            'news': [
                'bucket(rank(vec_avg(nws18_mltpl_cmp_event_relevance)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(mws59_event_fiscal_year)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(nws18_multiple_comp_qmb)), range="0.1, 1, 0.1")',
            ],
            # 没有ILLIQUID_MINVOL1M, 没有D0
            'option': [
                'bucket(rank(vec_avg(opt14_adjustment)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(opt14_delta)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(opt14_gamma)), range="0.1, 1, 0.1")',
            ],
            'other': [
                'bucket(rank(vec_avg(oth323_esor)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(oth323_esod)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(oth323_ibs)), range="0.1, 1, 0.1")',
            ],
            'pv': [
                'sta2_top1200_fact4_c50',
                'sta2_top1200_fact1_c50',
                'sta3_pvgroup4_sector',
            ],
            'risk': [
                'bucket(rank(vec_avg(rsk60_last)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(rsk60_offer)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(rsk60_crowding)), range="0.1, 1, 0.1")',
            ],
            # 没有D0
            'sentiment': [
                'bucket(rank(vec_avg(snt27_avgranking)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(snt27_rank)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(snt27_totaldomains)), range="0.1, 1, 0.1")',
            ],
            # 没有D0
            'shortinterest': [
                'bucket(rank(vec_avg(shrt3_bar)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(shrt3_utilizationpercent_units)), range="0.1, 1, 0.1")',
            ],
            'socialmedia': [
                'bucket(rank(vec_avg(scl12_buzz)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(scl12_sentiment)), range="0.1, 1, 0.1")',
            ],
        },
        0: {
            'analyst': [
                'bucket(rank(anl11_citreg_industryperc), range="0.1, 1, 0.1")',
                'bucket(rank(anl11_cit1reg_industryrnk), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(anl4_ady_down)), range="0.1, 1, 0.1")',
            ],
            'earnings': [
                'bucket(rank(vec_avg(nws77_document_sentiment)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(ern11_composite_sentiment_score)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(nws77_composite_sentiment_score)), range="0.1, 1, 0.1")',
            ],
            'fundamental': [
                'bucket(rank(enterprise_value), range="0.1, 1, 0.1")',
                'bucket(rank(cashflow_fin), range="0.1, 1, 0.1")',
                'bucket(rank(cashflow_op), range="0.1, 1, 0.1")',
            ],
            'insiders': [
                'bucket(rank(vec_avg(insd1_gvkey)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(insd1_price)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(insd1_shares)), range="0.1, 1, 0.1")',
            ],
            # 没有ILLIQUID_MINVOL1M
            'institutions': [
                'bucket(rank(vec_avg(inst1_value)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(inst1_shares)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(inst1_holdings)), range="0.1, 1, 0.1")',
            ],
            # 没有ILLIQUID_MINVOL1M, 没有D0
            'macro': [
                'bucket(rank(mcr10_value), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(mcr27_company_jobsactive)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(mcr27_country)), range="0.1, 1, 0.1")',
            ],
            'model': [
                'bucket(rank(oth432_aitl_trkdpitdeltapredict_funda_predict), range="0.1, 1, 0.1")',
                'bucket(rank(oth432_deltapredictfcf_q_predict), range="0.1, 1, 0.1")',
                'bucket(rank(mdl50_bk_drai_score_chg_1w), range="0.1, 1, 0.1")',
            ],
            'news': [
                'bucket(rank(vec_avg(nws18_mltpl_cmp_event_relevance)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(mws59_event_fiscal_year)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(nws18_multiple_comp_qmb)), range="0.1, 1, 0.1")',
            ],
            # 没有ILLIQUID_MINVOL1M, 没有D0
            'option': [
                'bucket(rank(vec_avg(opt14_adjustment)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(opt14_delta)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(opt14_gamma)), range="0.1, 1, 0.1")',
            ],
            'other': [
                'bucket(rank(vec_avg(oth323_esor)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(oth323_esod)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(oth323_ibs)), range="0.1, 1, 0.1")',
            ],
            'pv': [
                'sta2_top1200_fact4_c50',
                'sta2_top1200_fact1_c50',
                'sta3_pvgroup4_sector',
            ],
            'risk': [
                'bucket(rank(vec_avg(rsk60_last)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(rsk60_offer)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(rsk60_crowding)), range="0.1, 1, 0.1")',
            ],
            # 没有D0
            'sentiment': [
                'bucket(rank(vec_avg(snt27_avgranking)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(snt27_rank)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(snt27_totaldomains)), range="0.1, 1, 0.1")',
            ],
            # 没有D0
            'shortinterest': [
                'bucket(rank(vec_avg(shrt3_bar)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(shrt3_utilizationpercent_units)), range="0.1, 1, 0.1")',
            ],
            'socialmedia': [
                'bucket(rank(vec_avg(scl12_buzz)), range="0.1, 1, 0.1")',
                'bucket(rank(vec_avg(scl12_sentiment)), range="0.1, 1, 0.1")',
            ],
        },
    },
    'ASI': {
        1: {
            'analyst': [
                'anl52_3000_backfill_d1_02c',
                'anl52_3000_backfill_d1_05c',
                'anl52_2000_backfill_d1_05c',
            ],
            'earnings': [
                'rank(ern3_next_interval)',
                'rank(ern3_next_reptime)',
                'rank(ern3_pre_reptime)',
            ],
            'fundamental': [],
            'imbalance': [
                'rank(imb1_imbalance)',
                'rank(imb1_datatime)',
                'rank(imb1_value)',
            ],
            'insiders': [
                'rank(vec_avg(insd1_gvkey))',
                'rank(vec_avg(insd1_tradesignificance))',
                'rank(vec_avg(insd1_shares))',
            ],
            'institutions': [
                'rank(io_fund_pct)',
                'rank(io_fund_number)',
                'rank(io_fund_mv)',
            ],
            'macro': [
                'rank(mcr38_bb_direction)',
                'rank(mcr38_change)',
                'rank(mcr38_volume)',
            ],
            'model': [],
            'news': [
                'rank(news_cap)',
                'rank(news_atr14)',
                'rank(news_eod_close)',
            ],
            'option': [
                'rank(pcr_oi_270)',
                'rank(implied_volatility_put_270)',
                'rank(implied_volatility_call_270)',
            ],
            'other': [
                'oth455_customer_n2v_p10_q50_w5_kmeans_cluster_10',
                'oth455_relation_n2v_p50_q200_w5_kmeans_cluster_20',
                'oth455_competitor_n2v_p50_q200_w4_kmeans_cluster_20',
            ],
            'pv': [],
            'risk': [
                'rank(rsk62_5_return)',
                'rank(rsk62_1_return)',
                'rank(rsk70_mfm2_usfast_1drevrsl)',
            ],
            'sentiment': [
                'rank(snt1_d1_analystcoverage)',
                'rank(snt1_d1_netrecpercent)',
                'rank(snt1_cored1_score)',
            ],
            'shortinterest': [
                'rank(shrt2_t3m_volatility_rank)',
                'rank(shrt3_bar)',
                'star_si_cap_rank',
            ],
            'socialmedia': [
                'rank(snt_buzz)',
                'rank(snt_social_value)',
                'rank(snt_social_volume)',
            ],
        },
    },
    'CHN': {
        1: {
            'analyst': [
                'anl52_3000_backfill_d1_02c',
                'anl52_3000_backfill_d1_05c',
                'anl52_2000_backfill_d1_05c',
            ],
            'earnings': [
                'rank(ern3_next_interval)',
                'rank(ern3_next_reptime)',
                'rank(ern3_pre_reptime)',
            ],
            'fundamental': [],
            'imbalance': [
                'rank(imb1_imbalance)',
                'rank(imb1_datatime)',
                'rank(imb1_value)',
            ],
            'insiders': [
                'rank(vec_avg(insd1_gvkey))',
                'rank(vec_avg(insd1_tradesignificance))',
                'rank(vec_avg(insd1_shares))',
            ],
            'institutions': [
                'rank(io_fund_pct)',
                'rank(io_fund_number)',
                'rank(io_fund_mv)',
            ],
            'macro': [
                'rank(mcr38_bb_direction)',
                'rank(mcr38_change)',
                'rank(mcr38_volume)',
            ],
            'model': [],
            'news': [
                'rank(news_cap)',
                'rank(news_atr14)',
                'rank(news_eod_close)',
            ],
            'option': [
                'rank(pcr_oi_270)',
                'rank(implied_volatility_put_270)',
                'rank(implied_volatility_call_270)',
            ],
            'other': [
                'oth455_customer_n2v_p10_q50_w5_kmeans_cluster_10',
                'oth455_relation_n2v_p50_q200_w5_kmeans_cluster_20',
                'oth455_competitor_n2v_p50_q200_w4_kmeans_cluster_20',
            ],
            'pv': [],
            'risk': [
                'rank(rsk62_5_return)',
                'rank(rsk62_1_return)',
                'rank(rsk70_mfm2_usfast_1drevrsl)',
            ],
            'sentiment': [
                'rank(snt1_d1_analystcoverage)',
                'rank(snt1_d1_netrecpercent)',
                'rank(snt1_cored1_score)',
            ],
            'shortinterest': [
                'rank(shrt2_t3m_volatility_rank)',
                'rank(shrt3_bar)',
                'star_si_cap_rank',
            ],
            'socialmedia': [
                'rank(snt_buzz)',
                'rank(snt_social_value)',
                'rank(snt_social_volume)',
            ],
        },
    },
    'AMR': {
        1: {
            'analyst': [
                'anl52_3000_backfill_d1_02c',
                'anl52_3000_backfill_d1_05c',
                'anl52_2000_backfill_d1_05c',
            ],
            'earnings': [
                'rank(ern3_next_interval)',
                'rank(ern3_next_reptime)',
                'rank(ern3_pre_reptime)',
            ],
            'fundamental': [],
            'imbalance': [
                'rank(imb1_imbalance)',
                'rank(imb1_datatime)',
                'rank(imb1_value)',
            ],
            'insiders': [
                'rank(vec_avg(insd1_gvkey))',
                'rank(vec_avg(insd1_tradesignificance))',
                'rank(vec_avg(insd1_shares))',
            ],
            'institutions': [
                'rank(io_fund_pct)',
                'rank(io_fund_number)',
                'rank(io_fund_mv)',
            ],
            'macro': [
                'rank(mcr38_bb_direction)',
                'rank(mcr38_change)',
                'rank(mcr38_volume)',
            ],
            'model': [],
            'news': [
                'rank(news_cap)',
                'rank(news_atr14)',
                'rank(news_eod_close)',
            ],
            'option': [
                'rank(pcr_oi_270)',
                'rank(implied_volatility_put_270)',
                'rank(implied_volatility_call_270)',
            ],
            'other': [
                'oth455_customer_n2v_p10_q50_w5_kmeans_cluster_10',
                'oth455_relation_n2v_p50_q200_w5_kmeans_cluster_20',
                'oth455_competitor_n2v_p50_q200_w4_kmeans_cluster_20',
            ],
            'pv': [],
            'risk': [
                'rank(rsk62_5_return)',
                'rank(rsk62_1_return)',
                'rank(rsk70_mfm2_usfast_1drevrsl)',
            ],
            'sentiment': [
                'rank(snt1_d1_analystcoverage)',
                'rank(snt1_d1_netrecpercent)',
                'rank(snt1_cored1_score)',
            ],
            'shortinterest': [
                'rank(shrt2_t3m_volatility_rank)',
                'rank(shrt3_bar)',
                'star_si_cap_rank',
            ],
            'socialmedia': [
                'rank(snt_buzz)',
                'rank(snt_social_value)',
                'rank(snt_social_volume)',
            ],
        },
    },
    'JPN': {
        1: {
            'analyst': [
                'anl52_3000_backfill_d1_02c',
                'anl52_3000_backfill_d1_05c',
                'anl52_2000_backfill_d1_05c',
            ],
            'earnings': [
                'rank(ern3_next_interval)',
                'rank(ern3_next_reptime)',
                'rank(ern3_pre_reptime)',
            ],
            'fundamental': [],
            'imbalance': [
                'rank(imb1_imbalance)',
                'rank(imb1_datatime)',
                'rank(imb1_value)',
            ],
            'insiders': [
                'rank(vec_avg(insd1_gvkey))',
                'rank(vec_avg(insd1_tradesignificance))',
                'rank(vec_avg(insd1_shares))',
            ],
            'institutions': [
                'rank(io_fund_pct)',
                'rank(io_fund_number)',
                'rank(io_fund_mv)',
            ],
            'macro': [
                'rank(mcr38_bb_direction)',
                'rank(mcr38_change)',
                'rank(mcr38_volume)',
            ],
            'model': [],
            'news': [
                'rank(news_cap)',
                'rank(news_atr14)',
                'rank(news_eod_close)',
            ],
            'option': [
                'rank(pcr_oi_270)',
                'rank(implied_volatility_put_270)',
                'rank(implied_volatility_call_270)',
            ],
            'other': [
                'oth455_customer_n2v_p10_q50_w5_kmeans_cluster_10',
                'oth455_relation_n2v_p50_q200_w5_kmeans_cluster_20',
                'oth455_competitor_n2v_p50_q200_w4_kmeans_cluster_20',
            ],
            'pv': [],
            'risk': [
                'rank(rsk62_5_return)',
                'rank(rsk62_1_return)',
                'rank(rsk70_mfm2_usfast_1drevrsl)',
            ],
            'sentiment': [
                'rank(snt1_d1_analystcoverage)',
                'rank(snt1_d1_netrecpercent)',
                'rank(snt1_cored1_score)',
            ],
            'shortinterest': [
                'rank(shrt2_t3m_volatility_rank)',
                'rank(shrt3_bar)',
                'star_si_cap_rank',
            ],
            'socialmedia': [
                'rank(snt_buzz)',
                'rank(snt_social_value)',
                'rank(snt_social_volume)',
            ],
        },
    },
}

gp_ops = [
    'group_min',
    'group_median',
    'group_max',
    'group_rank',
    'group_scale',
    # 'group_count',
    'group_zscore',
    # 'group_std_dev',
    'group_sum',
    'group_neutralize',
]
