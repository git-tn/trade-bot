import os
from dotenv import load_dotenv

load_dotenv()

SERPAPI_KEY = os.getenv("SERPAPI_KEY", "")
DEMO_MODE = not bool(SERPAPI_KEY)

TRIP_TYPES = {
    "片道": 2,
    "往復": 1,
    "マルチシティ": 3,
}

TRAVEL_CLASSES = {
    "エコノミー": 1,
    "プレミアムエコノミー": 2,
    "ビジネス": 3,
    "ファースト": 4,
}

STOPS_OPTIONS = {
    "制限なし": 0,
    "直行便のみ": 1,
    "1回以内": 2,
    "2回以内": 3,
}

EXPLORE_MONTHS = {
    "今後6ヶ月": 0,
    "1月": 1,
    "2月": 2,
    "3月": 3,
    "4月": 4,
    "5月": 5,
    "6月": 6,
    "7月": 7,
    "8月": 8,
    "9月": 9,
    "10月": 10,
    "11月": 11,
    "12月": 12,
}

EXPLORE_DURATIONS = {
    "週末": 1,
    "1週間": 2,
    "2週間": 3,
}
